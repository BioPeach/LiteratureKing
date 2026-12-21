import re,html,hashlib,io,zipfile
from lxml import etree as ET
import library as L
def plain(t):
 return html.escape(t).replace('\n','<br>')
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def read(c,i,t):
 if c.execute("select 1 from sqlite_master where type='table' and name='note_styles'").fetchone():
  r=c.execute('select body from note_styles where pid=? and fingerprint=?',(i,digest(t))).fetchone()
  if r:return r[0]
 return plain(t)
def save(c,i,t,body):
 c.execute('create table if not exists note_styles(pid integer primary key references papers(id) on delete cascade,fingerprint text,body text)')
 c.execute('insert or replace into note_styles values(?,?,?)',(i,digest(t),body))
def get(i):
 d=L.detail(i)
 with L.db() as c:
  d['note']=c.execute('select note from papers where id=?',(i,)).fetchone()[0] or ''
  d['rich']=read(c,i,d['note']);d['revision']=digest(d['rich']+'\0'+d['note'])
 return d
def update(x):
 i=x['id'];t=x['note'];body=x['body']
 with L.db() as c:
  c.execute('begin immediate')
  old=c.execute('select note from papers where id=?',(i,)).fetchone()[0] or ''
  if digest(read(c,i,old)+'\0'+old)!=x['revision']:raise ValueError('笔记已有外部更新，未覆盖。请导出当前编辑内容后重新打开。')
  save(c,i,t,body)
  c.execute('update papers set note=? where id=?',(t,i))
 return digest(body+'\0'+t)
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
def val(n,k='val',default=''):
 return n.get(W+k,default) if n is not None else default
def tag(n):return n.tag.split('}')[-1] if isinstance(n.tag,str) else ''
def pt(v,scale=2):return str(float(v)/scale)+'pt'
def props(node):
 out={}
 if node is None:return out
 for el in node:
  k=tag(el);v=val(el);yes=v not in ['0','off','false','none']
  if k=='rFonts':
   a=val(el,'ascii') or val(el,'hAnsi');b=val(el,'eastAsia')
   if b or a:out['font-family']=','.join('"'+s+'"' for s in dict.fromkeys([a,b]) if s and re.fullmatch(r'[\w .-]+',s))
  elif k=='sz' and v.isdigit():out['font-size']=pt(v)
  elif k=='b':out['font-weight']='bold' if yes else 'normal'
  elif k=='i':out['font-style']='italic' if yes else 'normal'
  elif k in ('u','strike'):out['text-decoration']=('underline' if k=='u' else 'line-through') if yes else 'none'
  elif k=='color' and re.fullmatch('[a-fA-F0-9]{6}',v):out['color']='#'+v
  elif k=='highlight' and v.isalpha():out['background-color']=v
  elif k=='shd' and re.fullmatch('[a-fA-F0-9]{6}',val(el,'fill')):out['background-color']='#'+val(el,'fill')
  elif k=='vertAlign':out['vertical-align']={'superscript':'super','subscript':'sub'}.get(v,'baseline')
  elif k=='jc':out['text-align']={'left':'left','right':'right','center':'center','both':'justify','end':'right'}.get(v,'left')
  elif k=='ind':
   for name,css in [('left','margin-left'),('firstLine','text-indent')]:
    if val(el,name).isdigit():out[css]=pt(val(el,name),20)
  elif k=='spacing':
   for name in ['before','after']:
    if val(el,name).isdigit():out['margin-'+('top' if name=='before' else 'bottom')]=pt(val(el,name),20)
   if val(el,'line').isdigit():out['line-height']=str(int(val(el,'line'))/240) if val(el,'lineRule','auto')=='auto' else pt(val(el,'line'),20)
 return out
def css(d):return html.escape(';'.join(k+':'+v for k,v in d.items()))
def parse(raw,start=1,end=None):
 if len(raw)>48*1024**2:raise ValueError('DOCX 超过 48 MB')
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  def xml(name):
   if z.getinfo(name).file_size>24*1024**2:raise ValueError('文档内容过大')
   return ET.fromstring(z.read(name),parser=ET.XMLParser(resolve_entities=False,no_network=True,load_dtd=False))
  doc=xml('word/document.xml')
  import base64
  images={};size=0
  if 'word/_rels/document.xml.rels' in z.namelist():
   for rel in xml('word/_rels/document.xml.rels'):
    path=rel.get('Target','')
    if not re.fullmatch(r'media/[^/\\]+\.(?:png|jpe?g)',path,re.I):continue
    size+=z.getinfo('word/'+path).file_size
    if size>24000000:raise ValueError('内嵌图片超过 24 MB，请分段保存')
    blob=z.read('word/'+path)
    fmt='png' if blob.startswith(b'\x89PNG\r\n\x1a\n') else 'jpeg' if blob.startswith(b'\xff\xd8') else ''
    if fmt:images[rel.get('Id')]=('<img style="max-width:100%" alt="Word 插图" src="data:image/'+fmt+';base64,'+base64.b64encode(blob).decode()+'">',hashlib.sha256(blob).hexdigest()[:12])
  styles=xml('word/styles.xml') if 'word/styles.xml' in z.namelist() else ET.Element('styles')
 st={val(n,'styleId'):n for n in styles.findall(W+'style')}
 default=next((k for k,v in st.items() if val(v,'type')=='paragraph' and val(v,'default')=='1'),'Normal')
 def style(k,kind):
  result={};seen=set()
  while k and k in st and k not in seen:
   seen.add(k);node=st[k];result=props(node.find(W+kind))|result;k=val(node.find(W+'basedOn'))
  return result
 base=props(styles.find('.//'+W+'rPrDefault/'+W+'rPr'))
 blocks=[b for b in doc.find(W+'body') if tag(b) in ('p','tbl')]
 if end is None:end=len(blocks)
 if type(start)!=int or type(end)!=int or not 1<=start<=end<=len(blocks):raise ValueError('段落编号无效，表格计为一个段落')
 def paragraph(p):
  name=val(p.find(W+'pPr/'+W+'pStyle')) or default
  par=style(name,'pPr')|props(p.find(W+'pPr'))
  common=base|style(name,'rPr')
  texts=[];spans=[]
  for r in p.iter(W+'r'):
   fmt=common|style(val(r.find(W+'rPr/'+W+'rStyle')),'rPr')|props(r.find(W+'rPr'))
   t=''.join((n.text or '') if tag(n)=='t' else {'br':'\n','cr':'\n','tab':'\t'}.get(tag(n),'') for n in r)
   if t:texts.append(t);spans.append('<span style="'+css(fmt)+'">'+plain(t)+'</span>')
   for image in r.findall('.//{*}blip'):
    key=image.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed')
    if key in images:
     markup,fingerprint=images[key];spans.append(markup);texts.append('【插图 '+fingerprint+'】')
  return ''.join(texts),'<p style="'+css(par)+'">'+(''.join(spans) or '<br>')+'</p>'
 text=[];body=[]
 for b in blocks[start-1:end]:
  if tag(b)=='p':
   t,h=paragraph(b);text.append(t);body.append(h)
  else:
   body.append('<table>')
   for tr in b.findall(W+'tr'):
    body.append('<tr>');row=[]
    for td in tr.findall(W+'tc'):
     parts=[paragraph(p) for p in td.findall(W+'p')]
     row.append(' '.join(t for t,h in parts));body.append('<td>'+''.join(h for t,h in parts)+'</td>')
    body.append('</tr>');text.append('\t'.join(row))
   body.append('</table>')
 if not ''.join(text).strip():raise ValueError('选定内容没有可读取的文字')
 return dict(text='\n'.join(text).strip(),body=''.join(body),blocks=len(blocks))
