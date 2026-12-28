"""Local routing for final-answer citations. Never persist prompts or answers as hook state."""
from contextlib import closing
from pathlib import Path
import hashlib, json, os, re, sqlite3, time
import library as L

LABELS={'codex':'Codex','work':'ChatGPT Work','deepseek':'DeepSeek Harness'}
BLOCK=re.compile(r'(?:(?:不(?:要|用|必|需)?|禁止|别|勿)\s*(?:自动)?(?:归档|入库|记录引用|收录|写入)|(?:do not|don.t|never) (?:archive|record|save)|no archiving)',re.I)
CLEAN=re.compile(r'https?://\S+|www\.\S+|(?:[a-zA-Z]:[\\/]|\\\\|/(?:home|Users|mnt|tmp)/)[^\s，。；]+|[\w.+-]+@[\w.-]+\.\w+|\b[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}\b|\b[\da-f]{32,}\b|(?:sk-|ghp_|github_pat_)[\w-]{8,}|(?:session|thread|turn|对话)[_-]?(?:id|标识)\s*[=：:]\s*[\w-]+',re.I)
def clean(v,n=400):
    if not isinstance(v,str): raise ValueError('记录内容需要文字')
    s=re.sub(r'(?s)\x60{3}.*?(?:\x60{3}|$)','[代码已略]',v)
    s=re.sub(r'\s+',' ',CLEAN.sub('[已隐去]',s)).strip()
    return s[:n]+('…' if len(s)>n else '')

def setup(c):
    c.execute('create table if not exists event_sources(eid text primary key,client text not null)')
    c.execute('create table if not exists paper_versions(pid integer,sha text,path text,primary key(pid,sha))')

def resolve(x,opts):
    # Only inspect explicit host markers, never derive a client from question text.
    hints=[os.getenv('LK_ASSISTANT_SOURCE','')]
    for m in (x,x.get('client'),x.get('metadata')):
        if isinstance(m,dict):
            hints.extend(m.get(k) for k in ('client','client_name','source','app','originator','surface','product','mode','name'))
    if x.get('transcript_path'):
        try:
            home=Path(os.getenv('CODEX_HOME') or Path.home()/'.codex')
            path=Path(x['transcript_path']).resolve()
            if path.suffix=='.jsonl' and path.is_relative_to((home/'sessions').resolve()):
                with path.open('rb') as f:head=json.loads(f.readline(65536))
                if head.get('type')=='session_meta':
                    hints.extend(head['payload'].get(k) for k in ('surface','mode','client_name','originator','source'))
        except (KeyError,TypeError,ValueError,OSError,AttributeError):pass
    for v in hints:
        if not isinstance(v,str):continue
        m=re.sub(r'[\W_]','',v.casefold())
        if m in ('chatgptwork','chatgptworklocal','work','worklocal','chatgptdesktop','chatgptworkdesktop'):return 'work'
        if m in ('codex','codexcli','codexide','codexvscode'):return 'codex'
    return 'work' if opts.get('fallbackWork') else 'codex'

def enabled(client,options=None):
    from assist243 import config
    cfg=options or config()
    return bool(cfg.get(client,client=='codex')) if client!='deepseek' else cfg.get('harness') and cfg.get('dshAuto')

def store_key(b):
    return hashlib.sha256(b.strip().encode()).hexdigest()

def state(b,write=None):
    p=L.ROOT/'Database'/'router250.sqlite3'
    if not b or not p.parent.is_dir() or (write is None and not p.is_file()):return {}
    with closing(sqlite3.connect(p,timeout=2)) as c,c:
        c.execute('create table if not exists turns(k text primary key,until integer,prefs text)')
        if write is not None:
            c.execute('delete from turns where until<unixepoch()')
            c.execute('insert or replace into turns values(?,unixepoch()+86400,?)',(store_key(b),L.enc(write)))
            return write
        r=c.execute('select prefs from turns where k=? and until>=unixepoch()',(store_key(b),)).fetchone()
        return json.loads(r[0]) if r else {}

def begin(x,b,cfg):
    src=resolve(x,cfg)
    note=x.get('prompt') or ''
    no=bool(BLOCK.search(note))
    # An explicit project tag is stronger than a candidate inferred from cwd.
    m=re.search(r'(?:所属(?:科研)?项目|归入项目|项目名|project)\s*[：:=]\s*[「“"]?([^」”"\s，。；,;]+)',note,re.I)
    skip=bool(re.search(r'示例|举例|核验|仅查库|本地查阅|仅本地|example|verify only',note,re.I))
    from assist243 import history_request
    work=None
    if not no and enabled(src,cfg) and not history_request(note) and not x.get('agent_id'):
        import fulltext253
        work=fulltext253.capture(x,cfg)
    state(b,dict(client=src,work253=work,history=history_request(note),blocked=no or not enabled(src,cfg),project=store_key(m[1].casefold()) if m else '',
                 fallback=bool(cfg.get('finishRefs') and not skip and not x.get('agent_id') and note.strip())))
    return enabled(src,cfg) and not no

def route(batch,project,source=None):
    rec=state(batch) if not source else {}
    from assist243 import config
    pref=config()
    src=source or rec.get('client') or resolve({},pref)
    if rec.get('history') or rec.get('history_done'):raise ValueError('历史补录请使用 import_history，勿将整理回执记为新回答')
    if rec.get('blocked') or not (pref['harness'] if src=='deepseek' else enabled(src,pref)):
        raise ValueError('本轮禁止归档或该软件来源未启用')
    if rec.get('project') and rec['project']!=store_key(project.strip().casefold()):
        raise ValueError('归档项目与明确指定的项目不同，请先核对')
    return src

def attach(c,e):
    src=e.get('client')
    if not src:return
    if src not in LABELS:raise ValueError('未知来源')
    c.execute('insert or ignore into event_sources values(?,?)',(e['token'],src))
    if c.execute('select client from event_sources where eid=?',(e['token'],)).fetchone()[0]!=src:
        raise ValueError('不同来源不可共用一个批次')

def source(batch):
    return state(batch).get('client','codex')

def suggest(s):
    text=re.sub(r'(?s)\x60{3}.*?(?:\x60{3}|$)','',s)
    return bool(re.search(r'(?im)^\s*(?:[-*]|\[?\d+[.、\]])?\s*.{1,76}(?:et al\.?|等[，,。.]).{0,110}\b(?:19|20)\d\d\b|(?:19|20)\d{2}\)\.\s+.{12,180}\.\s+[A-Z]|《[^》]{6,120}》.{0,40}(?:期刊|论文|杂志|(?:19|20)\d{2})|(?:[A-Z][a-z-]+,\s+[A-Z]\.\s*){1,5}.{0,130}\((?:19|20)\d{2}\)|https?://(?:[^ /]+\.)?(?:scielo\.org|researchgate\.net/publication|openalex\.org/W|semanticscholar\.org/paper|doi\.org/10\.|ssrn\.com/abstract|journals\.sagepub\.com)',text))

def check_stop(x,b,cfg):
    data=state(b)
    return not (data.get('blocked') or data.get('history') or data.get('history_done')) and enabled(data.get('client') or resolve(x,cfg),cfg)

def dsh_batch(b):
    return 'dsh-'+store_key('deepseek:'+b)

def automatic(packet):
    """Consume only completed root turns from the optional local Cordis companion."""
    import assist243,king_state,bridge
    cfg=assist243.config()
    if not enabled('deepseek',cfg) or cfg['mode']=='off' or (L.ROOT/'Database/mcp-access.json').exists():
        return {'status':'disabled'}
    q=packet.get('question','')
    text=packet.get('final','')
    if packet.get('completed') is not True or not q.strip() or BLOCK.search(q+' '+text) or re.search(r'示例|举例|核验|仅查库|本地查阅|仅本地|example|verify only',q,re.I):
        return {'status':'skipped'}
    b=packet.get('batch','')
    if not isinstance(b,str) or not b.strip() or len(b)>256:raise ValueError('缺少本轮批次')
    b=dsh_batch(b)
    if assist243.history_request(q) or state(b).get('history_done'):return {'status':'skipped'}
    found=references(text,b)
    saved=king_state.linked(b)
    if not found:return {'status':'already-linked' if saved else 'no-explicit-references'}
    if len(found)>50:return {'status':'review-limit'}
    project=packet.get('project','')
    with L.db() as c:
        if not c.execute('select 1 from projects where name=?',(project,)).fetchone():return {'status':'review-project'}
    receipt=bridge.cited(project,clean(q),'最终回答引用','参考文献',found,b,source='deepseek')
    return {'status':'checked',**{k:receipt.get(k,0) for k in ('new','events','failed','missing','links')}}

def main():
    import sys
    try:
        data=json.loads(sys.stdin.buffer.read(1024*1024+1).decode('utf8'))
        print(json.dumps(automatic(data)))
    except Exception:
        print('{"status":"review-failed"}')
        raise SystemExit(1)

if __name__=='__main__': main()


def references(text,b,explicit=False):
    import king_state
    # Avoid treating the search trace, fenced examples or unstructured prose as a bibliography.
    body=re.sub(r'(?s)\x60{3}.*?(?:\x60{3}|$)','',text)
    ref=re.search(r'(?im)^\s*(?:#{1,5}\s*)?(?:\*{2})?(参考文献|引用文献|文献来源|References|Bibliography)(?:\*{2})?[ ：:\t]*$',body)
    if explicit and not ref:return []
    part=re.split(r'(?m)^\s*#{1,5}\s+',body[ref.end():],maxsplit=1)[0] if ref else '\n'.join(re.findall(r'\[[^]\n]{4,220}\]\(https?://(?:doi\.org/10\.[^)]+|pubmed\.ncbi\.nlm\.nih\.gov/\d+/?)\)',body,re.I))
    found=[]
    saved=king_state.linked(b)
    for line in part.splitlines():
        ids=king_state.ids(line)
        if not ids or saved.intersection(ids):continue
        # One record per bibliographic entry. Multiple different DOIs on a line are ambiguous.
        if any(sum(k.startswith(v) for k in ids)>1 for v in ('10.','pmid:','pmc','arxiv:')):continue
        item={'reasons':['最终回答的参考文献']}
        for ident in ids:
            if ident.startswith('10.'): item['doi']=ident
            elif ident.startswith('pmid:'):item['pmid']=ident[5:]
            elif ident.startswith('pmc'):item['pmcid']=ident.upper()
            elif ident.startswith('arxiv:'):item['arxiv']=ident[6:]
        if len(item)>1 and item not in found:found.append(item)
    return found

def full_enabled(cfg, client):
    base=L.ROOT/'Database'
    return (cfg.get('finishRefs') and cfg['mode']!='off' and enabled(client,cfg)
            and (base/'full-access.enabled').exists()
            and not any((base/k).exists() for k in ('mcp-access.json','codex.disabled')))

def finish(payload,b,cfg):
    with L.undo250.step('助手补录引用'):return _finish(payload,b,cfg)

def _finish(payload,b,cfg):
    """Opt-in deterministic recovery. No internet calls and no extra assistant messages."""
    import king_state
    text=payload.get('last_assistant_message') or ''
    if (not text or len(text)>250000 or payload.get('agent_id')
            or BLOCK.search(text) or re.search(r'示例|仅核验|无需入库|未授权|请确认所属项目|example only',text,re.I)):return
    rec=state(b)
    src=rec.get('client')
    if rec.get('blocked') or not rec.get('fallback') or not full_enabled(cfg,src):return
    found=references(text,b,explicit=True)
    if not 1<=len(found)<=30:return
    eid=king_state.event(b)
    with L.db() as c:
        row=c.execute('select project from search_events where eid=?',(eid,)).fetchone()
        matches=[p for p, in c.execute('select name from projects') if store_key(p.casefold())==rec.get('project')]
    project=row[0] if row else (matches[0] if len(matches)==1 else None)
    if not project or route(b,project)!=src:return
    event=dict(client=src,token=eid,question='结束补录（未保存提问）',purpose='最终回答引用',
               keywords='DOI',reasons=['参考文献表中的明确 DOI'])
    pending=[]
    for item in found:
        doi=item.get('doi','')
        if not re.fullmatch(r'10\.\d{4,9}/[-.a-z0-9_/:();+]{1,200}',doi):continue
        try:
            import fulltext253
            obj=fulltext253.Search({'doi':doi})
            for path in fulltext253.recent(b):
                obj.local(path,True)
                if obj.data:break
            if not obj.data:obj.note('等待后台核验开放原文')
            record,_=fulltext253.save(obj,project,event)
            if not record['pdf']:pending.append((eid,record['id'],src,store_key(doi)))
        except (ValueError,OSError,sqlite3.IntegrityError):continue
    if pending:
        with closing(sqlite3.connect(L.ROOT/'Database/router250.sqlite3',timeout=2)) as r,r:
            r.execute('create table if not exists pending(eid text,pid integer,client text,k text, primary key(eid,pid))')
            r.executemany('insert or ignore into pending values(?,?,?,?)',pending)

def fill_one():
    """A disposable queue outside the library. Re-check identity and authority before retrieval."""
    import assist243,bridge
    db=L.ROOT/'Database/router250.sqlite3'
    if not db.is_file() or not assist243.config().get('finishRefs'):return
    with closing(sqlite3.connect(db,timeout=2)) as r,r:
        if not r.execute("select 1 from sqlite_master where name='pending'").fetchone():return
        work=r.execute("delete from pending where rowid=(select min(rowid) from pending) returning *").fetchone()
    if not work:return
    eid,pid,client,digest=work
    if not full_enabled(assist243.config(),client):return
    with L.db() as c:
        row=c.execute("""select p.doi,e.project from papers p join citation_links l on p.id=l.pid
            join search_events e on e.eid=l.eid join event_sources s on e.eid=s.eid
            join memberships m on p.id=m.pid and m.name=e.project
            where p.id=? and l.eid=? and s.client=? and p.file='' and p.trash=0""",(pid,eid,client)).fetchone()
    if not row or store_key(row[0])!=digest:return
    meta={'doi':row[0]}
    import fulltext253
    obj=fulltext253.Search(meta).run()
    if not full_enabled(assist243.config(),client):return
    with L.db() as c:
        if not c.execute("select 1 from papers where id=? and doi=? and file='' and trash=0",(pid,row[0])).fetchone():return
    fulltext253.save(obj,row[1],target=pid)
