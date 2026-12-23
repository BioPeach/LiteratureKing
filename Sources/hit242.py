"""Read-only, occurrence-level search results for the active document."""
import re,json,unicodedata,collections,heapq
import library as L
import documents250

def setup(c):
 c.execute('create table if not exists scan_lines242(pid integer,page integer,lines text,primary key(pid,page))')

def stream(c,i):
 fields=[('题名','title'),('中文题名','nullif(zh_title,title)'),('摘要','abstract'),('作者','authors'),('年份','year'),('期刊','journal'),('DOI','doi'),('作者单位',"json_extract(extra,'$.affiliation')"),('标签','tags')]
 row=c.execute('select '+','.join(v for k,v in fields)+' from papers where id=? and trash=0',(i,)).fetchone()
 if not row:return
 for (label,_),v in zip(fields,row):
  if v:yield '题录',label,{'题名' if label=='中文题名' else label},str(v),0
 for v, in c.execute('select name from chats240 where pid=? order by project,name',(i,)):
  yield '题录','对话标签',{'标签','对话标签'},v,0
 for n,sec,t in c.execute('select num,section,body from pages where pid=? order by cast(num as integer),rowid',(i,)):
  yield '原文','第 '+str(n)+' 页 · '+sec,{'全文',sec},t,int(n)
 note=c.execute('select note from papers where id=?',(i,)).fetchone()[0]
 if note:yield '笔记','阅读笔记',{'笔记'},note,0
 for k,loc,t,asset in c.execute('select kind,location,body,asset from extras240 where pid=? order by asset,rowid',(i,)):
  yield k,(loc,asset),{k},t,0
 for r in c.execute("select at,question,purpose,keywords,reason from trail where pid=? and purpose!='手动收录' order by at,rowid",(i,)):
  if all(v is not None for v in r[1:]):yield '足迹','检索足迹 · '+r[0][:10],{'检索足迹'},' '.join(r[1:]),0

def norm(t):
 return ''.join(v for v in unicodedata.normalize('NFKC',t).casefold() if v.isalnum() or v in '%+')
def glyphs(doc,n,ocr):
 page=doc[n-1];out=[];boxes=[]
 if ocr:
  for j,(s,x,y,r,b) in enumerate(ocr):
   for k,ch in enumerate(s):
    t=norm(ch)
    out.append(t);boxes.extend([(j,x+(r-x)*k/len(s),y,x+(r-x)*(k+1)/len(s),b)]*len(t))
 else:
  import pymupdf
  w,h=page.rect.width,page.rect.height
  j=0
  for block in page.get_text('rawdict',flags=pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES)['blocks']:
   for line in block.get('lines',[]):
    j+=1
    for span in line['spans']:
     for z in span['chars']:
      t=norm(z['c'])
      if not t:continue
      x,y,r,b=pymupdf.Rect(z['bbox'])*page.rotation_matrix
      out.append(t);boxes.extend([(j,x/w,y/h,r/w,b/h)]*len(t))
 return ''.join(out),boxes
def locate(text,boxes,h,positions,used):
 needle=norm(h['word'])
 if not needle:return []
 if needle not in positions:
  positions[needle]=[m.start() for m in re.finditer(re.escape(needle),text)]
 a=norm(h['left'])[-28:];b=norm(h['right'])[:28]
 def similarity(k):
  left=text[max(k-28,0):k]
  right=text[k+len(needle):k+len(needle)+28]
  score=0
  for s,t in [(a[::-1],left[::-1]),(b,right)]:
   for x,y in zip(s,t):
    if x!=y:break
    score+=1
  return score
 choices=positions[needle]
 if not choices:return []
 usedkey=(h['word'].lower(),needle)
 taken=used[usedkey]
 if len(choices)>600:
  k=choices[min(h['ord'],len(choices)-1)]
 else:
  available=[k for k in choices if k not in taken]
  if not available:return []
  k=max(available,key=similarity)
 taken.add(k)
 rects=[]
 for j,x,y,r,b in boxes[k:k+len(needle)]:
  if rects and rects[-1][0]==j and x-rects[-1][3]<.045:
   prev=rects[-1];prev[1:]=min(prev[1],x),min(prev[2],y),max(prev[3],r),max(prev[4],b)
  else:rects.append([j,x,y,r,b])
 return [[round(min(1,max(0,v)),6) for v in box[1:]] for box in rects if box[3]>box[1] and box[4]>box[2]]
def hits(x):
 i=int(x['id']);rules=x['rules']
 if not 1<=len(rules)<=8:raise ValueError('检索条件无效')
 groups={}
 for label,t in rules:
  word=t.strip().lower()
  if not word or len(word)>2000:raise ValueError('关键词为空或过长')
  groups.setdefault(word,set()).add(label)
 start=max(0,int(x.get('offset',0)));take=160
 items=[];counts=collections.Counter();order=collections.Counter();total=0
 with L.db() as c:
  for k,label,fields,t,n in stream(c,i):
   src=''
   if isinstance(label,tuple):label,src=label
   words=[word for word,masks in groups.items() if masks.intersection(fields) or '全部' in masks]
   if not words:continue
   lower=t.lower()
   amounts={word:lower.count(word) for word in words}
   size=sum(amounts.values())
   if not size:continue
   counts[k]+=size
   if total+size<=start or total>=start+take:
    for word,count in amounts.items():order[k,n,word]+=count
    total+=size
    continue
   def occurrences(word):
    for m in re.finditer(re.escape(word),lower):yield m.start(),m.end(),word
   line=1;last=0
   for a,b,word in heapq.merge(*(occurrences(w) for w in words)):
    if total>=start+take:break
    idx=order[k,n,word];order[k,n,word]+=1
    if k=='笔记':line+=t.count('\n',last,a);last=a
    if start<=total<start+take:
     pos=documents250.location(label,t,a) if src else label
     if k=='笔记':pos+=' · 第 '+str(line)+' 行'
     items.append(dict(kind=k,label=pos,asset=src,page=n,ord=idx,left=t[max(0,a-52):a],word=t[a:b],right=t[b:b+68],context=t[max(0,a-260):a] if not n else '',tail=t[b:b+360] if not n else ''))
    total+=1
  file=c.execute("select file from papers where id=? and trash=0",(i,)).fetchone()
  if file and file[0] and re.fullmatch(r'Library/[a-f0-9]{64}\.pdf',file[0]):
   import pymupdf
   bypage=collections.defaultdict(list)
   for h in items:
    if h['page']:bypage[h['page']].append(h)
   if bypage:
    with pymupdf.open(L.ROOT/file[0]) as doc:
     for n,subset in bypage.items():
      try:
       row=c.execute('select lines from scan_lines242 where pid=? and page=?',(i,n)).fetchone()
       text,boxes=glyphs(doc,n,json.loads(row[0]) if row else None)
       positions={};used=collections.defaultdict(set)
       for h in subset:
        h['rects']=locate(text,boxes,h,positions,used)
        if h['rects']:
         y=h['rects'][0][1]
         h['position']='上部' if y<.33 else '中部' if y<.67 else '下部'
      except (ValueError,IndexError,RuntimeError):continue
 return dict(items=items,counts=counts,total=sum(counts.values()))
