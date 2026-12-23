"""Review DOCX sections before appending. Never accept file paths or HTML from clients."""
from similar23 import duplicate,facts
import time,uuid,re,os,json,threading
import library as L, richnotes as R,upgrade
from note_import import titlekey
from lxml import etree
import zipfile,io
cache={}
lock=threading.Lock()
def plan(raw):
 doc=R.parse(raw)
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  root=etree.fromstring(z.read('word/document.xml'),parser=etree.XMLParser(resolve_entities=False,no_network=True))
 lines=[''.join(n.text or '' for n in b.iter(R.W+'t')).strip() for b in root.find(R.W+'body') if R.tag(b) in ('p','tbl')]
 with L.db() as c:
  titles={};dois={}
  for i,t,d in c.execute('select id,title,doi from papers where trash=0'):
   titles.setdefault(titlekey(t),[]).append(i)
   if d:dois[d]=i
  for i,t in c.execute("select id,zh_title from papers where zh_title!='' and trash=0"):titles.setdefault(titlekey(t),[]).append(i)
  groups=[]
  for n,line in enumerate(lines,1):
   ds=upgrade.candidates(line)
   tt=titles.get(titlekey(re.sub(r'^(题名|标题|title)\s*[:：]\s*','',line,flags=re.I)),[])
   if not ds and not tt:continue
   ids=set(tt+[dois.get(d) for d in ds])
   if groups and groups[-1][1]==ids and n==groups[-1][0]+1:continue
   groups.append((n,ids))
  if not groups or any(lines[:groups[0][0]-1]):groups.insert(0,(1,set()))
  if len(groups)>300:raise ValueError('单份文档最多审核 300 个分段，请拆分文件')
  out=[]
  for j,(start,ids) in enumerate(groups):
   end=groups[j+1][0]-1 if j+1<len(groups) else len(lines)
   obj=R.parse(raw,start,end) if len(groups)>1 else doc
   row=dict(start=start,end=end,text=obj['text'],status='未匹配或标识冲突，跳过')
   out.append(row)
   if len(ids)!=1 or None in ids:continue
   i=next(iter(ids))
   title,note=c.execute('select title,note from papers where id=?',(i,)).fetchone()
   row.update(title=title,id=i,existing=note[:240])
   if duplicate(note,obj['text']):row.update(status='已有相同或高度相似的内容，跳过');continue
   import difflib
   def numbers(v):return re.findall(r'[+-]?\d+(?:\.\d+)?%?',v)
   def shape(v):return re.sub(r'[+-]?\d+(?:\.\d+)?%?','#',re.sub(r'\s+','',v))
   conflict=next(((a,b) for a in note.splitlines() for b in obj['text'].splitlines() if len(b)>6 and numbers(a) and numbers(b) and numbers(a)!=numbers(b) and .75<len(a)/len(b)<1.33 and difflib.SequenceMatcher(None,shape(a)[:600],shape(b)[:600]).ratio()>=.82),None)
   if not conflict:
    conflict=next(((a,b) for b in obj['text'].splitlines() for a in note.splitlines() if 4<len(b)<600 and .7<len(a)/len(b)<1.4 and facts(a)!=facts(b) and difflib.SequenceMatcher(None,a,b).ratio()>=.68),None)
   if conflict:row['existing']=conflict[0][:600]
   token=uuid.uuid4().hex
   with lock:
    for k in list(cache):
     if time.time()-cache[k][0]>1800:cache.pop(k)
    if len(cache)>=500:cache.pop(next(iter(cache)))
    cache[token]=(time.time(),i,title,R.digest(note+R.read(c,i,note)),obj)
   row.update(token=token,status='数字、单位或结论差异，请核对 '+', '.join(facts(conflict[0])[:6])+' → '+', '.join(facts(conflict[1])[:6]) if conflict else '已有笔记，请审核后追加' if note else '待确认')
  return out
def apply(items):
 if not items:raise ValueError('请勾选要导入的分段')
 with lock,L.db() as c:
  c.execute('begin immediate')
  changes={};count=0
  for token in items:
   if token not in cache or time.time()-cache[token][0]>1800:raise ValueError('预览已过期，请重新选择文档')
   _,i,title,rev,obj=cache[token]
   r=c.execute('select title,note from papers where id=? and trash=0',(i,)).fetchone()
   if not r or r[0]!=title or R.digest(r[1]+R.read(c,i,r[1]))!=rev:raise ValueError('文献或笔记已变化，本批未写入，请重新审核')
   t,b=changes.get(i,(r[1],R.read(c,i,r[1])))
   if duplicate(t,obj['text']):continue
   changes[i]=(t+('\n\n' if t else '')+obj['text'],b+('<br><br>' if t else '')+obj['body'])
   count+=1
  if changes:
   backup=L.ROOT/'Backups/ReadingNotes';backup.mkdir(exist_ok=True,parents=True)
   with (backup/(uuid.uuid4().hex+'.json')).open('x',encoding='utf8') as f:
    json.dump([dict(paper_id=i,before=t,rich_before=R.read(c,i,t)) for i in changes for t, in c.execute('select note from papers where id=?',(i,))],f,ensure_ascii=False)
    f.flush();os.fsync(f.fileno())
   for i,(t,b) in changes.items():
    R.save(c,i,t,b)
    c.execute('update papers set note=? where id=?',(t,i))
  return count
