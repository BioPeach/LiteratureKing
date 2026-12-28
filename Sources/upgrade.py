import hashlib,json,os,re,shutil,sqlite3,uuid
from pathlib import Path
import library as L
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def split(v):
 return list(dict.fromkeys(z.strip() for z in re.split('[,，;；\n]',', '.join(map(str,v)) if isinstance(v,list) else str(v or '')) if z.strip()))
def tidy(c,i):
 r=c.execute('select title,tags,extra from papers where id=?',(i,)).fetchone()
 x=json.loads(r['extra'])
 x['kind']=x['itemType']=x.get('kind') or x.get('itemType') or 'journalArticle'
 if x.get('affiliations') and not x.get('affiliation'):x['affiliation']=x['affiliations']
 src=split(x.get('keywords'))
 gen=split(x.get('自动关键词'))
 user=split(x.get('个人标签')) if '个人标签' in x else [z for z in split(r['tags']) if z not in src+gen]
 if not gen:
  stop=set('the using for with and from that through genome genomic their between across these via into are human'.split())
  gen=[s for s in re.findall(r'[A-Za-z][\w-]{3,}|[\u4e00-\u9fff]{2,8}',r['title']) if s.lower() not in stop][:5]
 x['自动关键词']=', '.join(z for z in gen if z not in src)
 x['个人标签']=', '.join(user)
 c.execute('update papers set tags=?,extra=? where id=?',(', '.join(dict.fromkeys(src+gen+user)),L.enc(x),i))
def pathof(rel):
 p=(L.ROOT/rel).resolve()
 if not p.is_relative_to((L.ROOT/'Attachments').resolve()):raise ValueError('附件位置异常')
 return p
def register(c,i,rel,reason,version='',key=''):
 p=pathof(rel);sha=digest(p)
 if key and key!=sha:raise ValueError('附件校验失败 '+p.name)
 c.execute('insert or ignore into attachments(pid,path,sha,version) values(?,?,?,?)',(i,rel,sha,version))
 aid=c.execute('select id from attachments where pid=? and sha=?',(i,sha)).fetchone()[0]
 c.execute('insert or ignore into usage_log(aid,reason,at) values(?,?,?)',(aid,reason,L.now()))
 return aid
def files(i,verify=False):
 with L.db() as c:
  out=[]
  for r in c.execute('select * from attachments where pid=?',(i,)):
   a=dict(r);p=pathof(a['path'])
   a['name']=p.name;a['exists']=p.is_file()
   a['usage']=[dict(z) for z in c.execute('select reason,at from usage_log where aid=?',(r['id'],))]
   if verify:a['verified']=a['exists'] and digest(p)==a['sha']
   out.append(a)
  return out
def attach(i,filename,reason,version=''):
 if re.fullmatch(r'(?:已下载|仅下载|下载|未使用|未读取|没有使用|未用|仅保存|备用|未调用|附件|无|测试|downloaded|unused|n/a)[。.!！ ]*',reason.strip(),re.I) or re.search('未查阅|没有查阅|未打开|没有打开|仅供备用|没有用到|只保存|未实际使用|未实际读取|没有实际使用|只下载|仅下载未',reason):
  raise ValueError('仅收录实际使用的附件，请写明具体用途')
 src=Path(filename)
 if not reason.strip() or not src.is_absolute() or str(src).startswith('\\\\') or not src.is_file() or src.suffix.lower() not in '.pdf .xls .xlsx .doc .docx .csv .tsv .txt .zip .png .jpg .tif .tiff .pptx .gz .json .xml .ods'.split():raise ValueError('需要已使用的本地附件与实际使用原因')
 with L.db() as c:
  c.execute('begin immediate')
  if not c.execute('select 1 from papers where id=? and trash=0',(i,)).fetchone():raise ValueError('无此文献')
  sha=digest(src)
  r=c.execute('select path from attachments where sha=?',(sha,)).fetchone()
  rel=r[0] if r else 'Attachments/files/'+sha+'/'+src.name
  p=pathof(rel);p.parent.mkdir(exist_ok=True,parents=True)
  if not p.exists():
   tmp=p.with_suffix('.'+uuid.uuid4().hex+'.part');shutil.copyfile(src,tmp);tmp.replace(p)
   L.undo250.created_file(c,p,sha)
  aid=register(c,i,rel,reason,version,sha)
 return {'id':aid,'sha':sha,'path':rel}
def migrate():
 with L.db() as c:
  if c.execute('pragma user_version').fetchone()[0]>=11:return
  if c.execute('select count(*) from papers').fetchone()[0]:
   d=sqlite3.connect(L.ROOT/'Backups'/('pre11-'+uuid.uuid4().hex+'.sqlite3'));c.backup(d);d.close()
  c.execute('begin immediate')
  if c.execute('pragma user_version').fetchone()[0]>=11:return
  for sql in [
   'create table attachments(id integer primary key,pid integer references papers,path text,sha text,version text,unique(pid,sha))',
   'create table usage_log(aid integer references attachments,reason text,at text,unique(aid,reason))',
   'create table search_events(eid text primary key,at text,question text,purpose text,keywords text,project text)',
   'create table citation_links(id integer primary key,eid text references search_events,pid integer references papers,reason text,token text unique,at text,unique(eid,pid))',
   'create index link_pid on citation_links(pid)',
   'create table ocr_pages(pid integer,page integer,status text,primary key(pid,page))',
   'create index year_title on papers(year,title collate nocase)',
   'create table identities(pid integer primary key,lookup text)',
   'create index idlookup on identities(lookup)',
   'alter table trail rename to trail_pre11',
   'create view trail as select l.id as rowid,l.pid,l.at,e.question,e.purpose,e.keywords,e.project,l.reason,l.token,l.eid from citation_links l join search_events e using(eid)'
  ]:c.execute(sql)
  for t in c.execute('select rowid,* from trail_pre11 order by rowid').fetchall():
   eid=t['token'].split(':')[0] if t['token'].startswith('final') else 'old'+str(t['rowid'])
   c.execute('insert or ignore into search_events values(?,?,?,?,?,?)',(eid,*list(t)[2:7]))
   c.execute('insert into citation_links values(?,?,?,?,?,?)',(t['rowid'],eid,t['pid'],t['reason'],t['token'],t['at']))
  for r in c.execute('select * from papers').fetchall():
   x=json.loads(r['extra'])
   for k,v in list(x.items()):
    if k.startswith('附件 ') and isinstance(v,str) and ' | SHA256 ' in v:
     rel,reason,h=v.split(' | ');register(c,r['id'],rel,reason,'历史附件',h.split()[-1])
     c.execute("update usage_log set at='' where aid in (select id from attachments where pid=?)",(r['id'],))
   tidy(c,r['id']);identity(c,r['id'])
  if c.execute('pragma foreign_key_check').fetchone():raise ValueError('外键异常')
  c.execute('pragma user_version=11')
def identity(c,i):
 from phase import key
 r=c.execute('select title,authors,year from papers where id=?',(i,)).fetchone()
 c.execute('insert or replace into identities values(?,?)',(i,L.enc([key(r[0]),key(r[1]),r[2]])))
def candidates(t):
 import unicodedata
 t=unicodedata.normalize("NFKC",t)
 return list(dict.fromkeys(L.norm(s.rstrip('.,;:。]')) for s in re.findall(r'(?<!\d)10\.\d{4,9}/[-._;()/:a-z0-9]+',t,re.I)))
def choose(doc,expected='',title=''):
 from phase import key
 text=doc[0].get_text()
 ids=candidates(text);preferred=L.norm(expected)
 if preferred:
  imprint=[v for line in text.splitlines() if re.search(r'(19|20)\d\d.*\d+.*doi\s*:',line,re.I) for v in candidates(line)]
  if len(ids)>1 and len(set(imprint))==1 and preferred!=imprint[0]:raise ValueError('题录 DOI 与期刊出版行不一致')
  if ids and preferred not in ids:raise ValueError('首页 DOI 候选与题录不匹配，保留原件待复核')
  if len(ids)>1 and len(key(title))>20 and not key(title).startswith('10') and key(title) not in key(text):raise ValueError('多 DOI 文件的题名不匹配')
  return preferred
 if len(ids)==1:return ids[0]
 if ids:
  imprint=[v for line in text.splitlines() if re.search(r'(19|20)\d\d.*\d+.*doi\s*:',line,re.I) for v in candidates(line)]
  if len(set(imprint))==1:return imprint[0]
  header=candidates(text[:text.lower().find('abstract')] if 'abstract' in text.lower() else text[:350])
  if len(header)==1:return header[0]
  raise ValueError('首页存在多个 DOI，请先添加正确题录再补充 PDF')
 return ''

