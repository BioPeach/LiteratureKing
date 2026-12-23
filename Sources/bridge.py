from library import *
from urllib.parse import quote,urlparse
def fetch(url,pdf=False):
 import httpx
 allowed=('www.nature.com','www.science.org','academic.oup.com','www.cell.com','www.sciencedirect.com','www.annualreviews.org','onlinelibrary.wiley.com','link.springer.com','journals.plos.org','www.mdpi.com','www.frontiersin.org','bioinformatics.oxfordjournals.org','europepmc.org','biorxiv.org','medrxiv.org','www.biorxiv.org','www.medrxiv.org','api.openalex.org','pmc-oa-opendata.s3.amazonaws.com','api.crossref.org','www.ebi.ac.uk','arxiv.org','pmc.ncbi.nlm.nih.gov','europepmc.org','www.ebi.ac.uk','www.ncbi.nlm.nih.gov')
 for _ in range(4):
  if urlparse(url).scheme!='https' or urlparse(url).hostname not in allowed:return
  with httpx.stream('GET',url,timeout=12) as r:
   if r.is_redirect:
    from urllib.parse import urljoin
    url=urljoin(url,r.headers['location']);continue
   r.raise_for_status()
   if not pdf:return json.loads(r.read())
   b=bytearray()
   for chunk in r.iter_bytes():
    b.extend(chunk)
    if len(b)>100*1024**2:raise ValueError('PDF 超过 100 MB，请手动导入')
   if b'%PDF-' in b[:1024]:return bytes(b)
def pmc_pdf(doi,pmc):
 if not re.fullmatch('PMC[0-9]+',pmc):return
 import httpx
 base='https://pmc-oa-opendata.s3.amazonaws.com/'
 try:
  index=httpx.get(base+'?list-type=2&prefix='+pmc+'.',timeout=10)
  keys=re.findall('<Key>('+pmc+r'\.\d+/'+pmc+r'\.\d+\.pdf)</Key>',index.text)
  for k in reversed(keys):
   raw=fetch(base+k,True)
   if raw:return raw
 except Exception:pass

def resolve(m):
 doi=norm(m.get('doi',''));aid=m.get('arxiv','');pmid=m.get('pmid','');pmc=m.get('pmcid','')
 from phase import enrich
 if doi and not m.pop('_pdf_only',False):enrich(m)
 if doi.startswith('10.48550/arxiv.'):aid=doi.split('arxiv.')[-1]
 if not any((doi,pmid,aid,pmc)):return None
 if aid and re.fullmatch(r'[\w./-]+',aid) and '..' not in aid:return fetch('https://arxiv.org/pdf/'+aid,True)
 query='DOI:"'+doi+'"' if doi else ('EXT_ID:'+pmid+' AND SRC:MED' if pmid else 'PMC_ID:'+pmc)
 try:
  data=fetch('https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&resultType=core&pageSize=1&query='+quote(query))
  r=data['resultList']['result'][0]
  if doi and norm(r.get('doi',''))!=doi:raise ValueError('DOI mismatch')
  for k,v in [('title','title'),('authors','authorString'),('year','pubYear'),('abstract','abstractText'),('journal','journalTitle'),('doi','doi')]:
   if not m.get(k):m[k]=r.get(v,'')
  for k in ('pmid','pmcid'):
   if r.get(k):m.setdefault(k,r[k])
  if r.get('isOpenAccess')=='Y' and re.fullmatch('PMC[0-9]+',r.get('pmcid','')):
   pmc=r['pmcid']
   raw=pmc_pdf(doi,pmc)
   if raw:return raw
   for url in (f'https://pmc-oa-opendata.s3.amazonaws.com/{pmc}.1/{pmc}.1.pdf','https://europepmc.org/articles/'+r['pmcid']+'?pdf=render','https://pmc.ncbi.nlm.nih.gov/articles/'+r['pmcid']+'/pdf/'):
    try:
     raw=fetch(url,True)
     if raw:return raw
    except Exception:pass
 except Exception:pass
 if doi:
  if doi.startswith(('10.1101/','10.64898/')):
   for domain in ['www.biorxiv.org','www.medrxiv.org']:
    try:
     raw=fetch('https://'+domain+'/content/'+quote(doi)+'.full.pdf',True)
     if raw:return raw
    except Exception:pass
  try:
   o=fetch('https://api.openalex.org/works/https://doi.org/'+quote(doi))
   if norm(o.get('doi',''))==doi:
    if not m.get('title'):m['title']=o.get('title','')
    for pmc in sorted(set(re.findall(r'PMC\d+',str(o.get('locations',[]))))):
     raw=pmc_pdf(doi,pmc)
     if raw:
      import pymupdf,upgrade
      from phase import key
      with pymupdf.open(stream=raw,filetype='pdf') as doc:
       text=doc[0].get_text()
       if doi in upgrade.candidates(text) and key(o.get('title','')) in key(text):return raw
    for loc in o.get('locations',[]):
     if loc.get('pdf_url') and loc.get('is_oa'):
      try:raw=fetch(loc['pdf_url'],True)
      except Exception:continue
      if raw:return raw
  except Exception:pass
  direct={'10.1038':'https://www.nature.com/articles/'+quote(doi.split('/',1)[-1])+'.pdf','10.1126':'https://www.science.org/doi/pdf/'+quote(doi),'10.1002':'https://onlinelibrary.wiley.com/doi/pdf/'+quote(doi),'10.1146':'https://www.annualreviews.org/doi/pdf/'+quote(doi)}
  url=direct.get(doi.split('/')[0])
  if url:
   try:
    raw=fetch(url,True)
    if raw:return raw
   except Exception:pass
 if doi and not m.get('title'):
  try:
   r=fetch('https://api.crossref.org/works/'+quote(doi))['message']
   m.update(title=r['title'][0],authors='; '.join(a.get('family','')+' '+a.get('given','') for a in r.get('author',[])),journal=(r.get('container-title') or [''])[0],year=str(r['issued']['date-parts'][0][0] or ''))
  except Exception:pass
 return None
def cited(project_name,question,purpose,keywords,papers,batch,*,online=False,authorize=None):
 if len(papers)<=1:return _cited(project_name,question,purpose,keywords,papers,batch,online=online,authorize=authorize)
 from concurrent.futures import ThreadPoolExecutor
 def run(pair):
  j,x=pair
  try:return _cited(project_name,question,purpose,keywords,[x],batch,online=online,authorize=authorize)['items'][0]
  except Exception:return dict(error='归档失败，请核对题录、项目归属和授权')
 with ThreadPoolExecutor(max_workers=3) as ex:out=list(ex.map(run,enumerate(papers)))
 for j,x in enumerate(out):
  if 'error' in x:x['position']=j+1
 valid={a['id']:a for a in out if 'id' in a}
 return dict(unique=len(valid),new=len({r['id'] for r in out if r.get('new')}),missing=sum(not r['pdf'] for r in valid.values()),links=sum(r.get('linked',0) for r in out),events=sum(r.get('trail',0) for r in out),failed=sum('error' in r for r in out),items=out)
def _cited(project_name,question,purpose,keywords,papers,batch,*,online=False,authorize=None):
 n=project(project_name)
 with db() as c:
  if c.execute("select 1 from projects limit 1").fetchone() and not c.execute('select 1 from projects where name=?',(n,)).fetchone():raise ValueError('请在 Codex 确认项目名并先在文献库中建立项目')
  existing=c.execute("select project from search_events where eid=?",('final'+hashlib.sha256(batch.strip().encode()).hexdigest(),)).fetchone()
  if existing and existing[0]!=n:raise ValueError('本轮已关联其他项目，请先核对')
 if not purpose.strip() or purpose=='手动收录':purpose='AI 自动归档'
 out=[]
 for j,x in enumerate(papers):
  try:
   m=dict(x);reasons=m.pop('reasons',[])
   if set(m)-set('title zh_title authors year journal doi abstract pmid pmcid arxiv'.split()) or not all(isinstance(v,str) for v in m.values()):
    raise ValueError('只接受题录字段和引用理由')
   for key_name,pattern in [('doi',r'10\.\d{4,9}/\S+'),('pmid',r'\d{1,10}'),('pmcid',r'PMC\d+'),('arxiv',r'(?:\d{4}\.\d{4,5}|[a-z.-]+/\d{7})(?:v\d+)?')]:
    value=norm(m.get('doi','')) if key_name=='doi' else m.get(key_name,'')
    if value and not re.fullmatch(pattern,value,re.I):raise ValueError('请核对论文标识')
   if not any(m.get(k) for k in ['doi','title','arxiv','pmid','pmcid']):raise ValueError('缺少题名或标识')
   if not reasons or not isinstance(reasons,list) or not all(isinstance(a,str) and a.strip() for a in reasons):raise ValueError('请提供每次引用的理由')
   data=None;warning=''
   with db() as c:
    known=c.execute("select file from papers p join memberships m on p.id=m.pid where m.name=? and p.doi=? and p.doi!='' and p.trash=0",(n,norm(m.get('doi','')))).fetchone()
   if online and not (known and known[0]):
    try:
     if authorize:authorize()
     data=resolve(m)
     if data and m.get('doi'):
      import pymupdf,upgrade
      from phase import key
      with pymupdf.open(stream=data,filetype='pdf') as doc:
       text=doc[0].get_text()
       if norm(m['doi']) not in upgrade.candidates(text) or (len(key(m.get('title','')))>10 and key(m['title']) not in key(text)):
        data=None;warning='开放原文与题录未完全核实，保留题录'
    except Exception as e:data=None;warning='原文待核验：'+type(e).__name__
   for k in ['pmid','pmcid','arxiv']:
    if m.get(k):m.setdefault('extra',{})[k]=m[k]
   if not m.get('title') and not m.get('doi'):m['title']=m.get('arxiv') or m.get('pmid') or m.get('pmcid')
   ev=dict(question=question,purpose=purpose,keywords=keywords,reasons=[a.strip() for a in reasons],token='final'+hashlib.sha256(batch.strip().encode()).hexdigest())
   try:first=put(m,n,data,ev,archive_scope=authorize)
   except ValueError as e:
    if not data:raise
    warning=str(e);first=put(m,n,None,ev,archive_scope=authorize)
   out.append({**first,'warning':warning})
  except Exception:out.append({'error':'归档失败，请核对题录、项目归属和授权','position':j+1})
 valid={a['id']:a for a in out if 'id' in a}
 return dict(unique=len(valid),new=len({r['id'] for r in out if r.get('new')}),missing=sum(not r['pdf'] for r in valid.values()),links=sum(r.get('linked',0) for r in out),events=sum(r.get('trail',0) for r in out),failed=sum('error' in r for r in out),items=out)
if __name__=='__main__':
 from private_mcp import serve
 serve()
