from library import *
import subprocess,sys
def auto_tags(m):
 v=m.get('tags') or m.get('keywords','')
 if isinstance(v,list):v=','.join(v)
 return ', '.join(dict.fromkeys(x.strip() for x in re.split('[,;，；\n]',str(v or '')) if x.strip()))
def key(s):return re.sub(r'[\W_]+','',str(s).casefold())
def similar(c,m):
 if not all(m.get(k) for k in ('title','year','authors')):return None
 found=c.execute('select p.* from identities i join papers p on p.id=i.pid where i.lookup=? limit 2',(enc([key(m['title']),key(m['authors']),m['year']]),)).fetchall()
 return found[0] if len(found)==1 else None
def tree(c):
 return {r[0]:r[1] for r in c.execute('select name,count(*) from memberships group by name')}
def move(old,new):
 old,new=project(old),project(new)
 if new.casefold().startswith(old.casefold()+'/'):raise ValueError('不能移动到自身的下级')
 with db() as c:
  c.execute('begin immediate')
  names=[r[0] for r in c.execute('select name from projects') if r[0]==old or r[0].startswith(old+'/')]
  if not names:raise ValueError('项目不存在')
  a=(ROOT/'Projects'/old).resolve();b=(ROOT/'Projects'/new).resolve()
  if not all(x.is_relative_to((ROOT/'Projects').resolve()) for x in (a,b)) or b.exists():raise ValueError('目标已存在或路径无效')
  if '/' in new:folder(new.rsplit('/',1)[0])
  for n in names:
   for t in ('projects','memberships'):c.execute(f'update {t} set name=? where name=?',(new+n[len(old):],n))
  for n in names:c.execute('update chat_aliases set project=? where project=?',(new+n[len(old):],n))
  for n in names:c.execute('update search_events set project=? where project=?',(new+n[len(old):],n))
  access=ROOT/'Database/mcp-access.json'
  if access.exists() and json.loads(access.read_text('utf8')).get('project') in names:
   access.unlink()  # Reusing an old project name must never restore MCP access.
  if a.exists():
   a.rename(b)
   try:c.commit()
   except Exception:b.rename(a);raise
def batch(x):
 ids=list(set(map(int,x['ids'])))
 with db() as c:
  c.execute('begin immediate')
  for i in ids:
   v=x['value'].strip()
   if x['op']=='project':link(c,i,project(v))
   elif x['op']=='detach':
    n=project(v);r=c.execute('select file from papers where id=?',(i,)).fetchone()
    if not c.execute('select 1 from memberships where pid=? and name=?',(i,n)).fetchone():continue
    if r[0]:
     for f in folder(n).glob(str(i)+'_*.pdf'):
      if (ROOT/r[0]).is_file() and f.samefile(ROOT/r[0]):f.unlink()
    c.execute('delete from memberships where pid=? and name=?',(i,n))
   else:
    xtra=json.loads(c.execute('select extra from papers where id=?',(i,)).fetchone()[0]);t=xtra.get('个人标签','')
    old=set(auto_tags({'tags':t}).split(', '));a=set(auto_tags({'tags':v}).split(', '))
    import upgrade
    xtra['个人标签']=', '.join(sorted((old|a if x['op']=='add' else old-a)-{''}));c.execute('update papers set extra=? where id=?',(enc(xtra),i));upgrade.tidy(c,i)
def check():
 with db() as c:
  bad=[]
  for r in c.execute("select id,file,sha from papers where file!=''"):
   p=ROOT/r['file']
   if not p.is_file():bad.append(str(r['id'])+' 缺失原文')
   elif hashlib.sha256(p.read_bytes()).hexdigest()!=r['sha']:bad.append(str(r['id'])+' 文件内容已变化')
  import upgrade
  for a in c.execute('select id,path,sha from attachments'):
   f=upgrade.pathof(a['path'])
   if not f.is_file() or upgrade.digest(f)!=a['sha']:bad.append('附件 '+str(a['id'])+' 校验失败')
  return dict(db=c.execute('pragma integrity_check').fetchone()[0],issues=bad)
def snapshot():
 root=ROOT/'Backups'/('完整-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'));root.mkdir()
 with db() as c:
  dst=sqlite3.connect(root/'library.sqlite3');c.backup(dst);dst.close()
 for name in ('Library','Attachments','Translations','Inbox'):
  if (ROOT/name).exists():shutil.copytree(ROOT/name,root/name)
 for name in ('journal-editions.sqlite3','theme-color.txt','column-widths.json','answer.key'):
  src=ROOT/'Database'/name
  if not src.exists():continue
  out=root/'Database'/name;out.parent.mkdir(exist_ok=True)
  if name.endswith('.sqlite3'):
   from contextlib import closing
   with closing(sqlite3.connect(src)) as source,closing(sqlite3.connect(out)) as target:source.backup(target)
  else:shutil.copy2(src,out)
 manifest={str(f.relative_to(root)):hashlib.file_digest(f.open('rb'),'sha256').hexdigest() for f in root.rglob('*') if f.is_file()}
 (root/'manifest.json').write_text(enc(manifest),'utf8')
 return str(root)
def restore(name):
 if not re.fullmatch(r'完整-\d{8}-\d{6}-\d{6}',name):raise ValueError('请选择完整快照')
 src=ROOT/'Backups'/name
 dest=ROOT/'Restored'/(name+'-'+uuid.uuid4().hex[:6])
 manifest=json.loads((src/'manifest.json').read_text('utf8'))
 for rel,digest in manifest.items():
  if Path(rel).is_absolute() or '..' in Path(rel).parts or not (dest/rel).resolve().is_relative_to(dest.resolve()):raise ValueError('快照路径异常')
  f=(src/rel).resolve()
  if not f.is_relative_to(src.resolve()) or hashlib.file_digest(f.open('rb'),'sha256').hexdigest()!=digest:raise ValueError('校验失败 '+rel)
  out=dest/rel if rel!='library.sqlite3' else dest/'Database'/rel
  out.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,out)
 c=sqlite3.connect(dest/'Database/library.sqlite3')
 try:
  if c.execute('pragma integrity_check').fetchone()[0]!='ok':raise ValueError('数据库异常')
  for n, in c.execute('select name from projects'): (dest/'Projects'/project(n)).mkdir(parents=True,exist_ok=True)
  for i,n,f,title in c.execute("select pid,name,file,title from memberships join papers on pid=id where file!=''"):
   if not re.fullmatch(r'Library/[a-f0-9]{64}\.pdf',f):raise ValueError('原文路径异常')
   filename=str(i)+'_'+re.sub(r'[\\/:*?"<>|\x00-\x1f]','_',title)[:55]+'.pdf'
   os.link(dest/f,dest/'Projects'/project(n)/filename)
 finally:c.close()
 return str(dest)
def daily():
 d=ROOT/'Backups'/('每日-'+datetime.date.today().isoformat()+'.sqlite3')
 if d.exists():return
 with db() as c:
  t=d.with_suffix('.part');z=sqlite3.connect(t);c.backup(z);z.close();t.replace(d)
def enrich(m):
 from bridge import fetch,quote
 doi=norm(m.get('doi') or '')
 if not re.fullmatch(r'10\.\d{4,9}/\S+',doi):return
 try:
  r=fetch('https://api.crossref.org/works/'+quote(doi,safe=''))['message']
  if norm(r['DOI'])!=doi:return
  def clean(v):return html.unescape(re.sub('<[^>]+>',' ',v)).strip()
  authors=r.get('author',[])
  fields={'title':clean((r.get('title') or [''])[0]),'authors':'; '.join((a.get('family','')+' '+a.get('given','')).strip() or a.get('name','') for a in authors),'journal':(r.get('container-title') or [''])[0],'year':str(r.get('issued',{}).get('date-parts',[[None]])[0][0] or ''),'abstract':clean(r.get('abstract','')),'tags':', '.join(r.get('subject',[]))}
  for k,v in fields.items():
   if v and not m.get(k):m[k]=v
  extra=m.setdefault('extra',{})
  for k,v in dict(volume=r.get('volume'),issue=r.get('issue'),pages=r.get('page'),ISSN=', '.join(r.get('ISSN',[])),publisher=r.get('publisher'),affiliation='; '.join(dict.fromkeys(x.get('name','') for a in authors for x in a.get('affiliation',[])))).items():
   if v and not extra.get(k):extra[k]=v
 except Exception:pass
def action(a,x):
 if a=='move':return move(x['old'],x['name'])
 if a=='batch':return batch(x)
 if a=='verify':return check()
 if a=='snapshot':return snapshot()
 if a=='snapshots':return sorted([d.name for d in (ROOT/'Backups').glob('完整-*') if (d/'manifest.json').exists()],reverse=True)
 if a=='restore':return restore(x['name'])
 if a=='jobs':
  import library
  with db() as c:return dict(network={},progress=library.progress.copy(),paused=library.paused,items=[list(r) for r in c.execute("select id,title,status from papers where trash=0 and (status in ('待索引','待 OCR','待版面解析') or status like '解析失败%' or status like '%版面解析待重试%' or status like '%页待识别') limit 100")])
 if a=='pause':
  import library
  library.paused=not library.paused
 if a=='tags':
  with db() as c:return sorted(set(t for r in c.execute("select tags from papers where tags!='' and trash=0") for t in auto_tags(dict(tags=r[0])).split(', ') if t))

