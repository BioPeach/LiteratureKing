"""Append-only tool for existing papers. No search events or PDF changes."""
import json,os,sys,uuid,unicodedata,re
import library as L
import richnotes as R
import similar23 as S
from pathlib import Path

def titlekey(value):
    return ' '.join(unicodedata.normalize('NFC',value).casefold().split())

def lines(t):
    return t.replace('\r\n','\n').replace('\r','\n')

def resolve(c,item):
    if not isinstance(item,dict) or set(item)-{'paper_id','title','doi','source','text','docx_path','start_block','end_block'}:
        raise ValueError('仅接受 paper_id、doi、title、source 和 text')
    for k in ('text','source','title','doi'):
        if not isinstance(item.get(k,''),str) or '\x00' in item.get(k,''):
            raise ValueError('字段应为纯文本')
    rich=None
    if 'docx_path' in item:
        p=Path(item['docx_path'])
        if item.get('text') or not p.is_absolute() or str(p).startswith(chr(92)*2) or p.suffix.lower()!='.docx' or not p.is_file() or p.stat().st_size>48*1024**2:raise ValueError('请提供本地 DOCX 完整路径，不要同时传 text')
        doc=R.parse(p.read_bytes(),item.get('start_block',1),item.get('end_block'))
        item=dict(item,text=doc['text']);rich=doc['body']
    text=lines(item.get('text','')).strip()
    if not text:raise ValueError('笔记内容为空')
    src=item.get('source','').strip()
    if len(src)>200 or re.search(r'[\r\n/\\]|https?:',src,re.I):
        raise ValueError('source 仅填写简短来源名，不要路径或链接')
    doi=L.norm(item.get('doi',''))
    title=titlekey(item.get('title',''))
    i=item.get('paper_id')
    if i is not None and (type(i) is not int or i<=0):raise ValueError('文献编号无效')
    if not (doi or title or i):raise ValueError('缺少文献编号、DOI 或完整题名')
    sql='select id,title,doi,note from papers where trash=0 and '
    if i:r=c.execute(sql+'id=?',(i,)).fetchone()
    elif doi:r=c.execute(sql+'doi=?',(doi,)).fetchone()
    else:
        c.create_function('note_title',1,titlekey)
        rows=c.execute(sql+'note_title(title)=? limit 2',(title,)).fetchall()
        if len(rows)>1:raise ValueError('同名文献不唯一，请补充 DOI 或编号')
        r=rows[0] if rows else None
    if not r:raise ValueError('未找到有效文献，可能在回收站')
    if doi and doi!=L.norm(r['doi']):raise ValueError('DOI 与文献编号不一致')
    if title and title!=titlekey(r['title']):raise ValueError('题名与目标文献不一致')
    block=('【'+src+'】\n' if src else '')+text
    return r,block,((R.plain('【'+src+'】')+'<br>' if src else '')+rich if rich else R.plain(block))

def append_notes(items:list[dict],dry_run:bool=True)->dict:
    """Preview or append user-authorized reading notes, e.g. notes extracted from Word.
    For Word notes preserve formatting: use local absolute docx_path instead of text, optional 1-based start_block and end_block inclusive (top-level paragraphs including empty ones and tables count as one each). Only import explicitly requested ranges. Plain notes use text.
    Only on explicit user request. For an editable PowerPoint page use pptx_path and slide_number (1-based). Use one item per slide. Highly similar notes are skipped.
    Each item has an identifier and paper_id or doi or exact full title, optional source (short label, no paths).
    Use dry_run=true first; inspect targets and fix conflicts. Then dry_run=false to append.
    All supplied identifiers must agree. No matching by guesses. Multiple notes per paper allowed.
    Never replace notes, create papers or record citations. Only for explicit requests to save notes."""
    if not items or len(items)>500:raise ValueError('每批需要 1 至 500 条笔记')
    result={'dry_run':dry_run,'events':0,'appended':0,'duplicates':0,'errors':0,'items':[]}
    changes={};slides=[]
    with L.db() as c:
        c.execute('begin' if dry_run else 'begin immediate')
        for num,item in enumerate(items,1):
            out={'position':num};result['items'].append(out)
            try:
                ppt=item.get('pptx_path') if isinstance(item,dict) else None
                if ppt:
                    src=Path(ppt);num=item.get('slide_number',1)
                    if not src.is_absolute() or str(src).startswith(chr(92)*2) or src.suffix.lower()!='.pptx' or not src.is_file() or src.stat().st_size>128*1024**2 or 'text' in item or 'docx_path' in item:raise ValueError('请提供本地 PPTX 路径和页码')
                    content=S.slide_data(src,num)
                    item={k:v for k,v in item.items() if k not in ('pptx_path','slide_number')}
                    item['text']=content[0] or '演示文稿单页'
                r,block,formatted=resolve(c,item)
            except ValueError as exc:
                out.update(status='error',reason=str(exc));result['errors']+=1;continue
            i=r['id']
            out.update(paper_id=i,title=r['title'],doi=r['doi'],chars=len(block))
            old=changes[i]['after'] if i in changes else r['note'] or ''
            value=re.sub(r'^【[^】]+】\n','',block)
            dup=S.duplicate(old,value)
            if ppt:
                priorSlides=[S.slide_data(L.ROOT/'Attachments'/(sid+'.pptx')) for sid, in c.execute('select id from slides where pid=?',(i,)) if (L.ROOT/'Attachments'/(sid+'.pptx')).exists()]
                dup=any(S.same_slide(content,a) for a in priorSlides+[v[4] for v in slides if v[0]==i]) or (dup and bool(content[0]) and not content[1])
                if not dup:
                    sid=uuid.uuid4().hex;slides.append((i,sid,src,num,content))
                    formatted='<img data-sid="'+sid+'" alt="演示文稿单页" style="max-width:100%"><br>'+formatted
            if dup:
                out['status']='duplicate';result['duplicates']+=1;continue
            new=old+('\n\n' if old else '')+block
            prior=changes[i]['rich_after'] if i in changes else R.read(c,i,old)
            change=changes.setdefault(i,dict(paper_id=i,title=r['title'],doi=r['doi'],before=r['note'] or '',rich_before=prior))
            change['rich_after']=prior+('<br><br>' if old else '')+formatted
            change['after']=new
            # preserve original before state

            out['status']='pending'
        result['targets']=len(changes)
        result['ready']=not result['errors']
        if not changes or result['errors'] or dry_run:return result
        folder=L.ROOT/'Backups'/'ReadingNotes'
        folder.mkdir(exist_ok=True,parents=True)
        path=folder/(L.now().replace(':','-')+'-'+uuid.uuid4().hex+'.json')
        with path.open('x',encoding='utf8') as f:
            json.dump(list(changes.values()),f,ensure_ascii=False,indent=2)
            f.flush();os.fsync(f.fileno())
        for i,sid,src,num,content in slides:
            if S.slide_data(src,num)!=content:raise ValueError('幻灯片已变动，请重新预览')
            S.save_slide(src,num,L.ROOT/'Attachments'/(sid+'.pptx'))
            c.execute('insert into slides values(?,?)',(sid,i))
        for i,data in changes.items():
            c.execute('update papers set note=? where id=? and trash=0',(data['after'],i))
            R.save(c,i,data['after'],data['rich_after'])
            if c.execute('select note from papers where id=?',(i,)).fetchone()[0]!=data['after']:
                raise RuntimeError('写入校验失败，整批回滚')
        for out in result['items']:
            if out['status']=='pending':
                out['status']='appended';result['appended']+=1
        result['backup']=str(path.relative_to(L.ROOT))
    return result

if __name__=='__main__':
    req=json.load(sys.stdin)
    if type(req.get('dry_run',True)) is not bool:raise ValueError('dry_run 只能为布尔值')
    print(json.dumps(append_notes(**req),ensure_ascii=False))
