import re,unicodedata,hashlib,zipfile,io
from lxml import etree as ET
def normalized(s):
 s=re.sub(r'(?<=\d)[,\s，、;；:：]+(?=\d)','|',s)
 return re.sub(r'[\s，。,:：;；、!！?？“”"‘’·]','',''.join(unicodedata.normalize('NFKC',s).lower()))
def facts(s):
 text=unicodedata.normalize('NFKC',s).casefold()
 return re.findall(r'\d+(?:[.,]\d+)?(?:e[-+]?\d+)?(?:\s*(?:%|‰|[a-zμµ]{1,7}(?:/[a-zμµ]{1,7})?|人|例|倍|周|天|月|年|岁|分钟|毫升|毫克))?|[<>≤≥±=+-]|显著|不|非|未|无|增加|减少|提高|降低|上调|下调|阳性|阴性|negative|positive|not|increase|decrease|without|significant',text)
def duplicate(old,text):
 n=normalized(text)
 if not n or not old:return False
 if len(n)<18:return any(normalized(p)==n and facts(p)==facts(text) for p in old.splitlines())
 def features(v):return re.findall(r'\d+(?:\.\d+)?%?|[-+><=≤≥]|不|非|未|无|否|增|减|高|低|升|降|阳性|阴性|negative|positive|not|increase|decrease|without|significant',v)
 def grams(v):return {v[j:j+4] for j in range(len(v)-3)}
 group=grams(n)
 for paragraph in [old,*re.split(r'\n\s*\n',old),*old.splitlines()]:
  a=normalized(re.sub(r'^【[^】]{1,200}】\s*','',paragraph))
  if facts(re.sub(r'^【[^】]{1,200}】\s*','',paragraph))!=facts(text):continue
  if a==n:return True
  if len(n)<45 or not .92<=len(a)/len(n)<=1.08 or features(a)!=features(n):continue
  other=grams(a)
  if len(other&group)/max(len(group),len(other),1)>=.92:return True
 return False
def slide_data(path,num=1):
 import posixpath
 with zipfile.ZipFile(path) as z:
  def xml(name):
   if z.getinfo(name).file_size>16000000:raise ValueError('单页超过上限')
   return ET.fromstring(z.read(name),parser=ET.XMLParser(resolve_entities=False,no_network=True))
  ids=xml('ppt/presentation.xml').findall('{*}sldIdLst/{*}sldId')
  if type(num)!=int or not 1<=num<=len(ids):raise ValueError('PPT 页码错误')
  rel=ids[num-1].get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
  target=next(r.get('Target') for r in xml('ppt/_rels/presentation.xml.rels') if r.get('Id')==rel)
  name=posixpath.normpath(posixpath.join('ppt',target)).lstrip('/')
  page=xml(name)
  text='\n'.join(''.join(p.itertext()).strip() for p in page.findall('.//{*}p')).strip()
  links=posixpath.join(posixpath.dirname(name),'_rels',posixpath.basename(name)+'.rels')
  media=[]
  if links in z.namelist():
   for r in xml(links):
    if r.get('Type','').split('/')[-1] in ('image','chart','oleObject') and r.get('TargetMode')!='External':
     fn=posixpath.normpath(posixpath.join(posixpath.dirname(name),r.get('Target'))).lstrip('/')
     with z.open(fn) as f:media.append(hashlib.file_digest(f,'sha256').hexdigest())
  return text,sorted(media),hashlib.sha256(ET.tostring(page)).hexdigest(),len(ids)
def same_slide(a,b):
 return a[1]==b[1] and (a[2]==b[2] or bool(a[0]) and (normalized(a[0])==normalized(b[0]) or duplicate(a[0],b[0])))
def save_slide(src,num,dest):
 import pythoncom,win32com.client,shutil
 pythoncom.CoInitialize()
 doc=None
 try:
  try:app=win32com.client.Dispatch('PowerPoint.Application')
  except Exception:app=win32com.client.Dispatch('KWPP.Application')
  doc=app.Presentations.Open(str(src),-1,-1,0)
  for i in range(doc.Slides.Count,0,-1):
   if i!=num:doc.Slides.Item(i).Delete()
  doc.SaveAs(str(dest),24)
  doc.Slides.Item(1).Export(str(dest.with_suffix('.png')),'PNG',1100,round(1100*doc.PageSetup.SlideHeight/doc.PageSetup.SlideWidth))
 finally:
  if doc is not None:doc.Saved=-1;doc.Close()
  pythoncom.CoUninitialize()
