import library as L,upgrade,re,hashlib,uuid,io,zipfile
from pathlib import Path
from phase import key
exts='.pdf .xls .xlsx .doc .docx .csv .tsv .txt .zip .png .jpg .tif .tiff .pptx .gz .json .xml .ods'.split()
def inspect(raw,name,i):
 ext=Path(name).suffix.lower()
 if not raw or ext not in exts or Path(name).name!=name or re.search(r'[\\/:*?"<>|\x00-\x1f]',name):raise ValueError('无效文件或不支持的格式')
 t=L.detail(i)
 text=title=authors='';pages=0
 if ext=='.pdf':
  import pymupdf
  with pymupdf.open(stream=raw,filetype='pdf') as doc:
   if not doc.page_count or doc.needs_pass:raise ValueError('加密或空 PDF')
   pages=len(doc);p=doc[0];text=p.get_text()
   if len(text.strip())<24:
    try:
     import documents250
     text=documents250.local_ocr(p) or text
    except Exception:pass
   title=(doc.metadata.get('title') or '').strip()
   authors=(doc.metadata.get('author') or '').strip()
   if len(title)<8 or title.lower().endswith(('.doc','.docx','.pdf')) or key(title) not in key(text):
    blocks=[(max(s['size'] for s in spans),' '.join(s['text'] for s in spans).strip()) for b in p.get_text('dict',flags=0)['blocks'] if b.get('lines') for spans in [[s for line in b['lines'] for s in line['spans'] if s['text'].strip()]] if spans]
    title=max((v for v in blocks if 8<=len(v[1])<=450),default=(0,''))[1]
 elif ext=='.zip':
  import documents250
  text=' '.join(t for n,t in documents250.zip_text(io.BytesIO(raw)))[:16000]
 elif ext in ('.jpg','.jpeg','.png','.tif','.tiff'):
  import pymupdf,documents250
  with pymupdf.open(stream=raw,filetype=ext[1:]) as doc:
   try:text=documents250.local_ocr(doc[0])
   except Exception:pass
 elif ext in ('.txt','.csv','.tsv','.xml','.json'):text=raw[:16000].decode('utf8','ignore')
 elif ext in ('.docx','.xlsx','.pptx'):
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   for fn in ('word/document.xml','xl/sharedStrings.xml','ppt/slides/slide1.xml'):
    if fn in z.namelist():
     with z.open(fn) as f:text=re.sub('<[^>]+>',' ',f.read(65536).decode('utf8','ignore'))
 ids=upgrade.candidates(text[:5000]);d=ids[0] if len(ids)==1 else ''
 sameTitle=len(key(t['title']))>=10 and key(t['title']) in key(text[:4000])
 conflict=bool(t['doi'] and ids and t['doi'] not in ids)
 match=not conflict and (sameTitle or (d and d==t['doi']))
 state='DOI 不一致' if conflict else ('题名吻合' if sameTitle else 'DOI 吻合') if match else '无法确认一致，请核对题名和首页'
 if sameTitle:title=t['title']
 year=re.search(r'\b(?:19|20)\d{2}\b',text[:1500])
 sha=hashlib.sha256(raw).hexdigest()
 with L.db() as c:
  existing=c.execute("select id,title,doi,file from papers where trash=0 and ((doi=? and doi!='') or sha=?) order by sha=? desc limit 1",(d,sha,sha)).fetchone()
 return dict(name=name,title=title,authors=authors,year=year[0] if year else '',pages=pages,doi=d,candidates=ids[:6],snippet=' '.join(text.split())[:640],state=state,conflict=conflict,match=bool(match),target={k:t[k] for k in ('id','title','doi','authors','year','journal','projects','file')},existing=dict(existing) if existing else None)
def save(raw,x):
 info=inspect(raw,x['name'],x['id']);target=info['target'];other=info['existing']
 supp=x['kind']=='supp';new=x['dest']=='new';reason=x.get('reason','').strip()
 if supp and not reason:raise ValueError('请填写实际使用原因')
 if not supp and not info['pages']:raise ValueError('正文需要 PDF')
 if not new:
  if x['dest']=='other':
   if not other:raise ValueError('请重新核对已有文献')
   target=L.detail(other['id'])
  elif info['conflict']:raise ValueError('标识冲突，未写入原条目')
  if not supp and target['file']:raise ValueError('已有原文，未覆盖')
  if not target['projects']:raise ValueError('缺少项目')
  project=target['projects'][0];meta=dict(title=target['title'],doi=target['doi'] or (info['doi'] if not supp else ''))
 else:
  project=L.project(x['project']);meta={k:x.get(k,'').strip() for k in ('title','doi','authors','year','journal')}
  if not meta['title']:raise ValueError('请填写新文献题名')
  if key(meta['title'])==key(target['title']) and not (meta['doi'] and target['doi'] and L.norm(meta['doi'])!=target['doi']):raise ValueError('与原题录同名，请核对后选择已有条目')
  if info['doi'] and not supp and L.norm(meta['doi'])!=info['doi']:raise ValueError('请核对首页 DOI')
 def attach(c,pid):
  sha=hashlib.sha256(raw).hexdigest()
  if c.execute('select 1 from papers where sha=?',(sha,)).fetchone():raise ValueError('这是已入库的正文文件')
  old=c.execute('select path from attachments where sha=?',(sha,)).fetchone()
  rel=old[0] if old else 'Attachments/files/'+sha+'/'+info['name']
  path=upgrade.pathof(rel);path.parent.mkdir(exist_ok=True,parents=True)
  if not path.exists():
   tmp=path.with_suffix('.'+uuid.uuid4().hex+'.part');tmp.write_bytes(raw);tmp.replace(path)
   L.undo250.created_file(c,path,sha)
  upgrade.register(c,pid,rel,reason,'手动添加',sha)
 if supp and not new:
  with L.db() as c:
   c.execute('begin immediate')
   if not c.execute('select 1 from papers where id=? and title=? and doi=? and trash=0',(target['id'],target['title'],target['doi'])).fetchone():raise ValueError('题录已变动')
   attach(c,target['id'])
  return dict(id=target['id'])
 return L.put(meta,project,None if supp else raw,target=None if new else target['id'],new_only=new,on_save=attach if supp else None)
