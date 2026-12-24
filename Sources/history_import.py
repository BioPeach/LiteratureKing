"""Opt-in backfill of verified final answers. Never scans conversations."""
from datetime import datetime
from pathlib import Path
from threading import Lock
import hashlib
import json
import re
import secrets
import time

import archive250 as ar
import chat240
import library as L
from phase import key

MAX_BYTES = 4 * 1024**2
TEMPLATE = dict(
    at="YYYY-MM-DD HH:MM:SS", source="codex", project="", chat="",
    question="", purpose="", keywords="", confirmed=False,
    papers=[dict(title="", doi="", reasons=[""])])
HELP = {
    "template": [TEMPLATE],
    "rules": "仅受托补录可核实的历史最终回答，禁录、示例、核验、仅浏览的跳过。每答一条，confirmed=true 表示已核实引用。"
             "at 填原时间或真实日期，来源 codex/work/deepseek/unknown。project 必须已存在。"
             "question 为原提问或简短概括，chat 为原对话名，可选。无依据不猜测，不能填本次整理时间。"
             "papers 每篇包含 reasons 和 paper_id 或题录，可含 zh_title、authors、year、journal、abstract、pmid、pmcid、arxiv。"
             "同日同题且缺具体时间的不同回答可加 sequence 从 1 编号，重试不变。不要传会话 ID、原回答、网址或笔记。",
    "workflow": "先查本地库，项目不明先问。传 records 和本轮 batch 预览，核对后仅传 preview_id 提交。按回执 events 统计新增历史回答，links 统计新增关联。不要把本次整理再记入 record_citations。"
}
FIELDS = set("title zh_title authors year journal doi abstract pmid pmcid arxiv".split())
IDENTIFIERS = dict(doi=r"10\.\d{4,9}/\S+", pmid=r"\d{1,10}", pmcid=r"PMC\d+",
                   arxiv=r"(?:\d{4}\.\d{4,5}|[a-z.-]+/\d{7})(?:v\d+)?")


def text(raw, limit=400, required=False):
    if not isinstance(raw, str) or len(raw) > limit:
        raise ValueError(f"须提供 {limit} 字以内的文字")
    value = ar.clean(raw.strip(), limit)
    if required and not value.replace("[已隐去]", "").replace("[代码已略]", "").strip():
        raise ValueError("缺少可核实的问题、题名或引用理由")
    return value


def stamp(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d\d-\d\d(?:[T ]\d\d:\d\d(?::\d\d(?:\.\d{1,6})?)?(?:Z|[+-]\d\d:\d\d)?)?", value):
        raise ValueError("请填写原回答时间，至少精确到日，不能用整理时间代替")
    try:
        at = datetime.fromisoformat(value)
        if at.tzinfo:
            at = at.astimezone().replace(tzinfo=None)
    except (ValueError, OverflowError):
        raise ValueError("原回答时间无效") from None
    if at > datetime.now():
        raise ValueError("原回答时间不能在未来")
    # Keep the precision supplied by the user. Never invent midnight.
    if len(value) == 10:
        return at.date().isoformat()
    return at.isoformat(timespec="seconds" if value[16:17] == ":" else "minutes")


def paper(raw, allow_files, scoped):
    if not isinstance(raw, dict):
        raise ValueError("每篇文献必须单独填写")
    allowed = {"paper_id", "reasons"}
    if not scoped:
        allowed |= FIELDS
    if allow_files:
        allowed |= {"local_pdf", "used_attachments"}
    if set(raw) - allowed:
        raise ValueError("不支持该字段。单项目仅用 paper_id 和 reasons，桌面 JSON 不接受文件路径")
    pid = raw.get("paper_id")
    if pid is not None and (type(pid) is not int or not 0 < pid < 2**63):
        raise ValueError("无效的文献编号")
    reasons = raw.get("reasons")
    if not isinstance(reasons, list) or not 1 <= len(reasons) <= 30:
        raise ValueError("请提供当时实际引用的理由 reasons")
    reasons = list(dict.fromkeys(text(r, 300, True).replace("；", "，") for r in reasons))
    meta = {}
    for k in FIELDS & raw.keys():
        value = raw[k]
        if k == "year" and type(value) is int:
            value = str(value)
        if k in IDENTIFIERS:
            if not isinstance(value, str):
                raise ValueError("文献标识需为文字")
            value = value.strip()
            if k == "doi":
                value = L.norm(value)
            if k == "pmcid":
                value = value.upper()
            if value and (len(value)>256 or not re.fullmatch(IDENTIFIERS[k], value, re.I) or "://" in value):
                raise ValueError("请核对 " + k)
        else:
            value = text(value, 24000 if k == "abstract" else 2500)
        if value:
            meta[k] = value
    if not pid and not any(meta.get(k) for k in ("title", *IDENTIFIERS)):
        raise ValueError("需提供库内编号 paper_id、题名或论文标识")
    files = []
    attachments = raw.get("used_attachments", [])
    if not isinstance(attachments, list) or len(attachments)>30:
        raise ValueError("请核对已使用附件清单")
    for a in attachments:
        if not isinstance(a, dict) or set(a)-{"used","reason","version","local_file"} or a.get("used") is not True:
            raise ValueError("仅接收已核实使用过的附件")
        files.append((file_path(a.get("local_file")), text(a.get("reason"),300,True), text(a.get("version",""),80)))
    pdf = file_path(raw["local_pdf"], True) if raw.get("local_pdf") else ""
    return dict(pid=pid, meta=meta, reasons=reasons, pdf=pdf, attachments=files)


def file_path(raw, pdf=False):
    if not isinstance(raw,str) or not raw or raw.replace("\\","/").startswith("//"):
        raise ValueError("请提供本机文件的绝对路径")
    path = Path(raw)
    if not path.is_absolute() or (pdf and path.suffix.lower()!=".pdf"):
        raise ValueError("请核对本地文件类型和位置")
    return raw


def normalize(raw, allow_files, scope):
    if not isinstance(raw,dict) or set(raw)-set("at source project chat question purpose keywords confirmed papers sequence".split()):
        raise ValueError("仅接受历史回答的结构化字段，请勿传整段对话或会话标识")
    if raw.get("confirmed") is not True:
        raise ValueError("仅在核实本条为历史最终回答、且确实引用这些论文后设置 confirmed=true")
    n = L.project(text(raw.get("project"), 200, True))
    if scope and n != scope["project"]:
        raise ValueError("不在已授权项目内")
    source = text(raw.get("source","unknown"), 40).lower()
    src = {v.lower(): k for k,v in ar.LABELS.items()}.get(source, source)
    if src not in (*ar.LABELS, "unknown"):
        raise ValueError("来源请选择 codex、work、deepseek 或 unknown")
    at = stamp(raw.get("at"))
    seq = raw.get("sequence",1)
    if type(seq) is not int or not 1 <= seq <= 100000:
        raise ValueError("sequence 需要正整数")
    if scope and not scope.get("context") and any(raw.get(k) for k in ("question","purpose","keywords")):
        raise ValueError("当前项目未授权保存提问等上下文，请省略并用 sequence 区分同一时间的回答")
    if scope and not scope.get("chat") and raw.get("chat"):
        raise ValueError("当前项目未授权保存对话名")
    chat = raw.get("chat","")
    if not isinstance(chat,str) or (chat and (not chat240.valid(chat) or text(chat,160)!=chat.strip())):
        raise ValueError("请仅提供原对话名称，勿含网址、个人路径或标识")
    chat = chat240.group(chat or "")
    question = text(raw.get("question",""),1400,not scope or bool(scope.get("context")))
    purpose = text(raw.get("purpose",""))
    if purpose == "手动收录":
        raise ValueError("手动收录不产生历史检索足迹")
    words = raw.get("keywords","")
    if isinstance(words,list) and all(isinstance(w,str) for w in words):
        words = "、".join(words)
    items = raw.get("papers")
    if not isinstance(items,list) or not items:
        raise ValueError("至少需要一篇已确认引用的文献")
    papers = []
    for i,item in enumerate(items,1):
        try:
            papers.append(paper(item,allow_files,scope))
        except ValueError as e:
            raise ValueError(f"第 {i} 篇：{e}") from None
    return dict(at=at,client=src,project=n,chat=chat,sequence=seq,question=question,
                purpose=purpose,keywords=text(words),papers=papers)


def question_key(question):
    return " ".join(question.split()).casefold().rstrip("？?。").rstrip()


def event_for(c,row):
    # One historical answer, independent of this import's batch, order, and paper list.
    n,src,at,q,seq = (row[k] for k in ("project","client","at","question","sequence"))
    if not c.execute("select 1 from projects where name=?", (n,)).fetchone():
        raise ValueError("找不到该科研项目，请确认项目名或在左栏新建项目")
    normalized = question_key(q)
    def token(client,when):
        return "hist"+ar.store_key(L.enc([n,client,when,normalized,seq]))
    eid = token(src,at)
    old = c.execute("select project from search_events where eid=?", (eid,)).fetchone()
    if old and old[0]!=n:
        raise ValueError("原项目已变更，请核对项目名")
    if not old:
        # Reuse an already archived answer only on an unambiguous match.
        hits = c.execute("""select e.eid,e.at,e.question,s.client from search_events e
          left join event_sources s using(eid)
          where e.project=? and e.purpose!='手动收录' and e.at>=? and e.at<?
          and (s.client=? or s.client is null or ?='unknown')""", (n,at[:10],at[:10]+"Z",src,src))
        matches = []
        ambiguous = False
        for match in hits:
            when = match["at"].replace(" ","T")
            if question_key(match["question"] or "") != normalized:
                if seq==1 and q and len(at)>=19 and when==at and match["client"]==src:
                    raise ValueError("同一来源和时间已有不同提问，请核实原提问。独立回答可用 sequence 区分")
                continue
            if match["eid"].startswith("hist"):
                # Distinct sequence numbers must stay distinct even if imported out of order.
                if match["eid"] not in (token(match["client"] or "unknown",when),token("unknown",when)):
                    continue
            elif seq!=1:
                continue
            elif q:
                ambiguous = True
            if when[:min(len(when),len(at))]==at[:min(len(when),len(at))]:
                matches.append(match)
        if len(matches)>1:
            raise ValueError("同一天有多条相同提问，请核实原回答的具体时间")
        if matches:
            eid = matches[0]["eid"]
            at = matches[0]["at"]
        elif ambiguous:
            raise ValueError("同日已有同一提问的足迹，请使用原足迹时间。若确为独立回答，请指定 sequence=2 或更大的序号")
    if row["chat"]:
        name=c.execute("select name from event_names where eid=?", (eid,)).fetchone()
        if name and name[0]!=row["chat"]:
            raise ValueError("该时间的同名提问已有不同对话名，请核对或用 sequence 区分")
    return dict(token=eid,at=at,client=None if src=="unknown" else src,chat=row["chat"],
                question=q,purpose=row["purpose"],keywords=row["keywords"])


def match(c,item,scope):
    pid,m = item["pid"], item["meta"]
    if pid:
        if scope and not c.execute("select 1 from memberships where pid=? and name=?", (pid,scope["project"])).fetchone():
            raise ValueError("文献不在已授权项目内")
        if not c.execute("select 1 from papers where id=? and trash=0",(pid,)).fetchone():
            raise ValueError("请核对文献编号或先从回收站恢复")
    ids = {pid} if pid else set()
    for k in IDENTIFIERS:
        if k not in m:
            continue
        col = "doi" if k=="doi" else "json_extract(extra,'$."+k+"')"
        ids.update(r[0] for r in c.execute(f"select id from papers where {col}=? collate nocase",(m[k],)))
    by_title = not ids and m.get("title")
    if by_title:
        hits = c.execute("select id,year,doi from papers where title=? collate nocase",(m["title"],)).fetchall()
        ids.update(r[0] for r in hits if not (r["year"] and m.get("year") and r["year"]!=m["year"]))
    if not ids:
        return
    if len(ids)>1:
        raise ValueError("标识冲突或同名文献不唯一，请先核对库内编号")
    old=c.execute("select * from papers where id=?",(next(iter(ids)),)).fetchone()
    if old["trash"]:
        raise ValueError("匹配到回收站中的文献，请先恢复")
    if by_title and m.get("authors") and old["authors"] and key(m["authors"])!=key(old["authors"]):
        raise ValueError("同名文献的作者不同，请先核对库内编号")
    extra=json.loads(old["extra"])
    for k in IDENTIFIERS:
        known=old["doi"] if k=="doi" else extra.get(k)
        if known and m.get(k) and str(known).casefold()!=m[k].casefold():
            raise ValueError("文献标识与已有题录冲突")
    if m.get("title") and old["title"]!=old["doi"] and key(m["title"])!=key(old["title"]):
        raise ValueError("题名与标识不一致，请核实原题名或使用已核对的编号")
    if m.get("year") and old["year"] and m["year"]!=old["year"] and not (pid or m.get("doi")==old["doi"]):
        raise ValueError("年份不一致，请核对同名文献")
    return old

def save_paper(c,row,ev,item,scope):
    old=match(c,item,scope)
    n=row["project"]
    event=dict(ev,reasons=item["reasons"])
    # Defer filesystem links until the exact preview has been checked.
    if old:
        pid=old["id"]
        # A repeat of the same historical answer must respect a later manual move.
        if not c.execute('select 1 from citation_links where pid=? and eid=?',(pid,event['token'])).fetchone():
            L.link(c,pid,n,preview=True)
        added,linked=L.save_event(c,pid,n,event)
        return dict(id=pid, new=False, trail=added, linked=linked, pdf=bool(old["file"]))
    if scope:
        raise ValueError("仅接受当前项目已有的文献编号")
    m=dict(item["meta"])
    m["extra"]={k:m[k] for k in ("pmid","pmcid","arxiv") if m.get(k)}
    if not m.get("title"):
        m["title"]=next(m[k] for k in IDENTIFIERS if k in m)
    return L.put(m,n,event=event,connection=c,preview=True,new_only=True)


def plan(c,rows,scope):
    seen=set()
    new=set()
    missing=set()
    work=[]
    links=added=0
    events=[]
    for index,row in enumerate(rows,1):
        try:
            event=event_for(c,row)
            info=dict(at=event["at"],project=row["project"],source=row["client"],chat=row["chat"],
                      question=row["question"],papers=[],new=False)
            for pos,item in enumerate(row["papers"],1):
                try:
                    r=save_paper(c,row,event,item,scope)
                except ValueError as e:
                    raise ValueError(f"第 {pos} 篇：{e}") from None
                pid=r["id"]
                seen.add(pid)
                if r["new"]:new.add(pid)
                if not r["pdf"]:missing.add(pid)
                if r["trail"]:info["new"]=True
                added+=r["trail"]
                links+=r["linked"]
                title,doi=c.execute("select title,doi from papers where id=?",(pid,)).fetchone()
                info["papers"].append(dict(id=pid,title=title[:240],doi=doi,new=r["new"],
                                           linked=bool(r["linked"]),pdf=r["pdf"],reasons=item["reasons"]))
                work.append((pid,row["project"],item))
            events.append(info)
        except ValueError as e:
            raise ValueError(f"第 {index} 条回答：{e}") from None
    return dict(answers=len(rows),events=added,links=links,unique=len(seen),new=len(new),
                existing=len(seen)-len(new),missing=len(missing),items=events), work


def complete_files(work,fetch_pdf,authorize):
    """Files are optional, after the metadata transaction. Failures can be retried."""
    import upgrade
    warnings=[]
    tried=set()
    attached=set()
    downloaded=set()
    for pid,n,item in work:
        authorize()
        local=item["pdf"]
        if local or (fetch_pdf and pid not in tried):
            tried.add(pid)
            with L.db() as c:
                r=c.execute("select title,doi,extra,file from papers where id=? and trash=0",(pid,)).fetchone()
            if r and not r["file"]:
                m=dict(title=r["title"],doi=r["doi"])
                m.update({k:str(v) for k,v in json.loads(r["extra"]).items() if k in IDENTIFIERS and v and k!="doi"})
                try:
                    if local:
                        p=Path(local)
                        if not p.is_file() or p.stat().st_size>100*1024**2:
                            raise ValueError("本地 PDF 不存在或超过 100 MiB")
                        data=p.read_bytes()
                    elif any(m.get(k) for k in IDENTIFIERS):
                        import bridge
                        if m["title"] in [m.get(k) for k in IDENTIFIERS]:m["title"]=""
                        data=bridge.resolve(m)
                    else:
                        data=None
                    if not data:
                        raise ValueError("未取得可核对的 PDF")
                    import pymupdf
                    with pymupdf.open(stream=data,filetype="pdf") as doc:
                        first=doc[0].get_text()
                    title=key(m.get("title",""))
                    if not ((r["doi"] and r["doi"] in upgrade.candidates(first)) or
                            (len(title)>=8 and title in key(first))):
                        raise ValueError("PDF 身份待核验")
                    authorize()
                    L.put(m,n,data,target=pid,keep_projects=True)
                    downloaded.add(pid)
                except Exception:
                    warnings.append(dict(id=pid,warning="原文未获取或未通过核验，保留题录"))
        for path,reason,version in item["attachments"]:
            authorize()
            try:
                result=upgrade.attach(pid,path,reason,version)
                attached.add(result["id"])
            except Exception:
                warnings.append(dict(id=pid,warning="已用附件未关联，请核对文件和用途"))
    return dict(saved_pdf=len(downloaded),attachments=len(attached),warnings=warnings)


def refresh_files(c,work,response):
    ids=set(pid for pid,_,_ in work)
    saved={pid for pid in ids if c.execute("select 1 from papers where id=? and file!=''",(pid,)).fetchone()}
    for answer in response["items"]:
        for paper in answer["papers"]:
            paper["pdf"]=paper["id"] in saved
    response["missing"]=len(ids-saved)


class Review:
    """One-use in-memory previews. Scoped to the desktop or one assistant process."""
    def __init__(self):
        self.lock=Lock()
        self.pending={}

    def run(self,records=None,preview_id="",*,fetch_pdf=False,allow_files=False,
            scope=None,authorize=lambda:None,batch=""):
        authorize()
        if not isinstance(preview_id,str) or not isinstance(batch,str) or type(fetch_pdf) is not bool:
            raise ValueError("无效的预览参数")
        if not preview_id and records is None:
            result=dict(HELP)
            if allow_files:
                result["files"]="按需在首次预览时设置 fetch_pdf=true 尝试补原文。也可传 local_pdf，used_attachments 按 record_citations 格式。"
            if scope:
                result["scope"]="仅用本项目 paper_id 和 reasons，不接收外部文件和新题录。"
                result["context"]=bool(scope.get("context"))
                result["chat"]=bool(scope.get("chat"))
                template=dict(TEMPLATE,project=scope["project"],papers=[dict(paper_id=0,reasons=[""])])
                if not result["context"]:
                    for k in ("question","purpose","keywords"):template.pop(k)
                if not result["chat"]:template.pop("chat")
                result["template"]=[template]
            return result
        if preview_id and (records is not None or fetch_pdf):
            raise ValueError("确认时仅提交 preview_id，无需重新发送内容")
        if not allow_files and fetch_pdf:
            raise ValueError("本入口不接受文件或联网下载")
        now=time.monotonic()
        with self.lock:
            self.pending={k:v for k,v in self.pending.items() if v[0]>now}
            pending=self.pending.pop(preview_id,None)
        if preview_id:
            if not pending or pending[1]!=scope:
                raise ValueError("预览已失效，请在同一连接重新预览")
            _,_,rows,expected,fetch_pdf,original=pending
            if batch and batch!=original:raise ValueError("需要使用本次整理的批次")
            batch=original
        else:
            if not isinstance(records,list) or not 1<=len(records)<=100 or len(L.enc(records).encode())>MAX_BYTES:
                raise ValueError("每批需 1 至 100 条回答，文件不超过 4 MiB")
            rows=[]
            for i,entry in enumerate(records,1):
                try:rows.append(normalize(entry,allow_files,scope))
                except ValueError as e:raise ValueError(f"第 {i} 条回答：{e}") from None
            if sum(len(r["papers"]) for r in rows)>500:
                raise ValueError("每批最多 500 条引用，请按回答分批")
        if batch:
            state=ar.state(batch)
            if state.get("blocked"):raise ValueError("本轮禁止入库")
            if state.get("project") and any(ar.store_key(r["project"].casefold())!=state["project"] for r in rows):
                raise ValueError("指定的项目与历史记录不同，请核对")
        with L.db() as c:
            c.execute("begin immediate")
            response,work=plan(c,rows,scope)
            digest=hashlib.sha256(L.enc(response).encode()).digest()
            if not preview_id:
                c.rollback()
                ticket=secrets.token_urlsafe(24)
                with self.lock:
                    if len(self.pending)>=8:self.pending.pop(next(iter(self.pending)))
                    self.pending[ticket]=(now+900,scope,rows,digest,fetch_pdf,batch)
                return dict(response,preview_id=ticket,preview=True,fetch_pdf=fetch_pdf,
                            requested_files=sum(bool(w["pdf"])+len(w["attachments"]) for _,_,w in work))
            if digest!=expected:
                raise ValueError("文献或足迹已变化，请重新预览")
            authorize()
            for pid,n in dict.fromkeys((pid,n) for pid,n,_ in work):
                if c.execute('select 1 from memberships where pid=? and name=?',(pid,n)).fetchone():
                    L.link(c,pid,n)
        response.update(preview=False,saved_pdf=0,attachments=0,warnings=[])
        if batch:
            state["history_done"]=True
            ar.state(batch,state)
        if allow_files and (fetch_pdf or any(i["pdf"] or i["attachments"] for _,_,i in work)):
            response.update(complete_files(work,fetch_pdf,authorize))
            with L.db() as c:refresh_files(c,work,response)
        return response


def register(server,authorize,scope=None,dsh=False):
    review=Review()
    def import_history(records:list[dict]|None=None,preview_id:str="",batch:str="",fetch_pdf:bool=False)->dict:
        """受托补录历史最终引用。无参数查看格式，records 和 batch 预览，preview_id 提交。"""
        authorize()
        if scope and scope.get("auto") and not preview_id and records is not None:
            import private_mcp
            if not private_mcp.permitted(scope,batch):raise ValueError("请使用当前已授权的批次")
        with L.undo250.step('导入历史足迹' if preview_id else None):
            result=review.run(records,preview_id,fetch_pdf=fetch_pdf,allow_files=not scope,
                              authorize=authorize,scope=scope,batch=ar.dsh_batch(batch) if dsh and batch else batch)
        # The assistant supplied the answers. Return only the fields needed for verification.
        if preview_id:
            result.pop("items",None)
        for item in result.get("items",[]):
            item.pop("question")
            for p in item["papers"]:p.pop("reasons")
        return result
    server.tool()(import_history)


desktop=Review()
