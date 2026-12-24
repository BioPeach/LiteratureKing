"""User-initiated WebDAV replication. Only a conditional HEAD update publishes a snapshot."""
import base64
import gzip
import hashlib
import json
import os
import re
import shutil
import tempfile
import threading
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import library as L
from upgrade import digest

LOCK=threading.Lock()
# Parent rows before children. Indexes and machine-local state are rebuilt, not uploaded.
TABLES=('papers','projects','memberships','marks','slides','attachments','usage_log',
        'search_events','citation_links','identities','note_styles','favfolders','favlinks',
        'event_names','event_sources','paper_versions','merges240','chat_aliases','group_names','group_choices',
        'journal_snapshots','activity23')
INDEXES=('pages','ocr_pages','extras240','files240','scan_lines242','journal_pending')
HEX=re.compile('[0-9a-f]{64}')
EXT='.pdf .xls .xlsx .doc .docx .csv .tsv .txt .zip .png .jpg .jpeg .tif .tiff .pptx .gz .json .xml .ods'.split()
LIMIT=256*1024**2

def encode(data):
    return json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()

def hashed(data):
    return hashlib.sha256(data).hexdigest()

def store(path,data):
    tmp=path.with_suffix('.'+uuid.uuid4().hex+'.part')
    tmp.write_bytes(encode(data))
    os.replace(tmp,path)

def settings():
    path=L.ROOT/'Database/webdav.json'
    v=json.loads(path.read_text('utf8')) if path.exists() else {}
    return dict(address=v.get('address',''),user=v.get('user',''),saved=bool(v.get('secret')),last=v.get('last',''))

def credentials(x):
    address=x['address'].strip().rstrip('/')
    a=urlsplit(address)
    if not a.hostname or a.username is not None or a.password is not None or a.query or a.fragment or '\\' in address:
        raise ValueError('请单独填写 WebDAV 目录地址和用户名')
    if a.scheme!='https' and not (a.scheme=='http' and a.hostname in ('127.0.0.1','localhost','::1')):
        raise ValueError('请使用 HTTPS 地址')
    user=x['user'].strip()
    if not user or ':' in user:raise ValueError('请填写有效用户名')
    path=L.ROOT/'Database/webdav.json'
    saved=json.loads(path.read_text('utf8')) if path.exists() else {}
    if (address,user)!=(saved.get('address'),saved.get('user')):saved={}
    password=x.get('password','')
    if not password and saved.get('secret'):
        import win32crypt
        password=win32crypt.CryptUnprotectData(base64.b64decode(saved['secret']),None,None,None,1)[1].decode()
    if not password:raise ValueError('请填写 WebDAV 密码或应用专用密码')
    cfg=dict(address=address,user=user,last=saved.get('last',''),base=saved.get('base',''))
    if x.get('remember'):
        import win32crypt
        cfg['secret']=base64.b64encode(win32crypt.CryptProtectData(password.encode(),'LiteratureKing',None,None,None,1)).decode()
    return cfg,password

def checked(name):
    parts=name.split('/')
    if (len(parts)<2 or parts[0] not in ('Library','Attachments') or
        any(not s or s in ('.','..') or s.endswith(('.',' ')) or re.search(r'[<>:"\\|?*\x00-\x1f]',s) or
            re.match(r'(?i)^(nul|prn|con|aux|com\d|lpt\d)(\.|$)',s) for s in parts)):
        raise ValueError('文件路径无效')
    if parts[0]=='Library':
        if not re.fullmatch(r'Library/[0-9a-f]{64}\.pdf',name):raise ValueError('原文路径无效')
    elif Path(name).suffix.lower() not in EXT:raise ValueError('附件类型不支持')
    p=L.ROOT/name
    if not p.resolve().is_relative_to(L.ROOT.resolve()/parts[0]) or p.is_symlink():raise ValueError('异常文件链接')
    return p

def columns(c,t):
    return [r[1] for r in c.execute('pragma table_info('+t+')') if not (t=='papers' and r[1]=='status')]

def expected(rows):
    files={}
    for row in rows['papers']:
        if row['file']:
            if row['file']!='Library/'+row['sha']+'.pdf':raise ValueError('PDF 与记录不一致')
            files[row['file']]=row['sha']
    for row in rows.get('paper_versions',[]):
        if row['path']!='Library/'+row['sha']+'.pdf' or not HEX.fullmatch(row['sha']):raise ValueError('多版本原文记录不一致')
        files[row['path']]=row['sha']
    for row in rows['attachments']:files[row['path'].replace('\\','/')]=row['sha']
    for row in rows['slides']:
        if not re.fullmatch('[a-f0-9]{32}',row['id']):raise ValueError('幻灯片编号异常')
        files['Attachments/'+row['id']+'.pptx']=None
    return files

def snapshot(c):
    rows={}
    for t in TABLES:
        fields=','.join(columns(c,t))
        rows[t]=[dict(r) for r in c.execute(f'select {fields} from {t} order by {fields}')]
    paths=expected(rows)
    for slide in rows['slides']:
        name='Attachments/'+slide['id']+'.png'
        if checked(name).is_file():paths[name]=None
    files={}
    for name,key in paths.items():
        f=checked(name)
        if not f.is_file():raise ValueError('本机有缺失文件，请先在「备份与校验」中核对')
        actual=digest(f)
        if key and key!=actual:raise ValueError('本机原文或附件校验失败，已停止')
        files[name]=[actual,f.stat().st_size]
    content=encode(dict(schema=1,rows=rows,files=files))
    if len(content)>LIMIT:raise ValueError('题录与笔记超过单次同步上限 256 MiB')
    return hashed(content),content,files,len(rows['papers'])

def validate(data,c):
    rows,files=data['rows'],data['files']
    for extra in ('event_sources','paper_versions','group_names','group_choices'):rows.setdefault(extra,[])
    if data['schema']!=1 or set(rows)!=set(TABLES):raise ValueError('同步版本不兼容')
    for t in TABLES:
        fields=set(columns(c,t))
        if any(set(r)!=fields for r in rows[t]):raise ValueError('同步字段不兼容')
    for r in rows['projects']:L.project(r['name'])
    projects={r['name'] for r in rows['projects']}
    for r in rows['group_names']+rows['group_choices']:
        if r['project'] not in projects or not isinstance(r['name'],str) or not r['name'].strip():
            raise ValueError('附属项目归属无效')
    mandatory=expected(rows)
    optional={'Attachments/'+r['id']+'.png' for r in rows['slides']}
    if set(mandatory)-set(files) or set(files)-set(mandatory)-optional:raise ValueError('文件清单不一致')
    seen=set()
    for name,(key,size) in files.items():
        checked(name)
        if name.lower() in seen or not HEX.fullmatch(key) or type(size)!=int or not 0<=size<=2**33 or mandatory.get(name) not in (None,key):
            raise ValueError('同步文件信息异常')
        seen.add(name.lower())

class Dav:
    def __init__(self,client,base):
        self.client=client
        self.url=base+'/LiteratureKing-v1/'
    def call(self,method,name,ok=(200,),**kw):
        r=self.client.request(method,self.url+name,**kw)
        if r.status_code not in ok:
            if r.status_code in (409,412,423):raise ValueError('远端已改变或锁定，请重新检查差异')
            raise ValueError('WebDAV 返回 HTTP '+str(r.status_code)+'，请检查地址、权限及空间')
        return r
    def head(self):
        r=self.call('GET','head.json',(200,404))
        if r.status_code==404:return {},''
        h=r.json()
        if not HEX.fullmatch(h['key']):raise ValueError('远端清单无效')
        return h,r.headers.get('etag','')
    def push(self,base,etag,key,raw,files,n):
        if base and (not etag or etag.startswith('W/')):raise ValueError('远端不提供强 ETag，已阻止覆盖')
        self.call('MKCOL','',(201,405))
        sent=0
        for path,(sha,size) in files.items():
            name=sha+'.bin'
            if self.call('HEAD',name,(200,404)).status_code==200:continue
            with checked(path).open('rb') as stream:
                self.call('PUT',name,(201,204,200),content=stream,headers={'Content-Length':str(size),'If-None-Match':'*'})
            if digest(checked(path))!=sha:raise ValueError('同步时文件已修改，请重试')
            sent+=1
        self.call('PUT',key+'.gz',(201,204,200),content=gzip.compress(raw,compresslevel=4,mtime=0))
        h=dict(key=key,previous=base,at=L.now(),count=n)
        condition={'If-Match':etag} if base else {'If-None-Match':'*'}
        if self.head()[0].get('key','')!=base:raise ValueError('远端版本已变化，请重试')
        self.call('PUT','head.json',(200,201,204),content=encode(h),headers=condition)
        if self.head()[0]!=h:raise ValueError('远端版本核对失败')
        return sent
    def download(self,name,p,size):
        with self.client.stream('GET',self.url+name) as r,p.open('xb') as f:
            if r.status_code!=200:raise ValueError('下载失败，远端文件或权限不完整')
            for block in r.iter_bytes(262144):
                if f.tell()+len(block)>size:raise ValueError('文件超出声明大小')
                f.write(block)
    def pull(self,remote,local,merge_base='',local_raw=None):
        with tempfile.TemporaryDirectory(dir=L.ROOT/'Backups') as tmp:
            root=Path(tmp)
            self.download(remote+'.gz',root/'snapshot.gz',LIMIT+1048576)
            with gzip.open(root/'snapshot.gz','rb') as f:raw=f.read(LIMIT+1)
            if len(raw)>LIMIT or hashed(raw)!=remote:raise ValueError('同步快照校验失败')
            data=json.loads(raw)
            with L.db() as c:validate(data,c)
            if merge_base:
                if not HEX.fullmatch(merge_base):raise ValueError('缺少共同版本')
                self.download(merge_base+'.gz',root/'base.gz',LIMIT+1048576)
                with gzip.open(root/'base.gz','rb') as f:prior=f.read(LIMIT+1)
                if len(prior)>LIMIT or hashed(prior)!=merge_base:raise ValueError('共同版本校验失败')
                base=json.loads(prior)
                with L.db() as c:validate(base,c)
                data=combine(base,json.loads(local_raw),data)
                with L.db() as c:validate(data,c)
            incoming={}
            for name,(key,size) in data['files'].items():
                p=checked(name)
                if p.exists() and digest(p)==key:continue
                if p.exists() and not re.fullmatch(r'Attachments/[a-f0-9]{32}\.(png|pptx)',name):
                    raise ValueError('同名文件内容冲突，未覆盖本机文件')
                dest=root/name
                dest.parent.mkdir(exist_ok=True,parents=True)
                self.download(key+'.bin',dest,size)
                if dest.stat().st_size!=size or digest(dest)!=key:raise ValueError('下载文件校验失败')
                incoming[name]=dest
            if self.head()[0].get('key')!=remote:raise ValueError('同步期间远端已变化')
            backup=apply(data,local,remote,incoming,root)
            return len(incoming),backup

def combine(base,left,right):
    # No remapping of IDs. Resolve independent changes to existing papers only.
    if base['files']!=left['files'] or base['files']!=right['files']:
        raise ValueError('文件发生变化，未合并')
    result={}
    for table in TABLES:
        a,b,c=[v['rows'][table] for v in (base,left,right)]
        if table=='activity23':
            result[table]=list({encode(r):r for r in a+b+c}.values())
            continue
        if table not in ('papers','identities','note_styles','journal_snapshots'):
            if a!=b or a!=c:raise ValueError('项目、批注或关联记录有变化，未合并')
            result[table]=a
            continue
        key='id' if table=='papers' else 'pid'
        x,y,z=[{v[key]:v for v in rows} for rows in (a,b,c)]
        if table=='papers':
            if x.keys()!=y.keys() or x.keys()!=z.keys():raise ValueError('无法合并新增或删除的条目')
            for i,v in x.items():
                if any(r[i][k]!=v[k] for k in ('doi','sha','file','trash','created') for r in (y,z)):
                    raise ValueError('文献身份发生变化，未合并')
        out=[]
        for i in x.keys()|y.keys()|z.keys():
            before,l,r=x.get(i),y.get(i),z.get(i)
            if l==r or r==before:chosen=l
            elif l==before:chosen=r
            else:raise ValueError('同一记录两端均有不同编辑，请核对后处理')
            if chosen:out.append(chosen)
        result[table]=out
    return dict(schema=1,rows=result,files=base['files'])

def equivalent(a,b):
    return a['files']==b['files'] and all(sorted(map(encode,a['rows'][k]))==sorted(map(encode,b['rows'][k])) for k in TABLES)

def apply(data,local,remote,incoming,temp):
    import phase
    backup=phase.snapshot()
    restored=[];created=[]
    try:
        with L.db() as c:
            c.execute('begin immediate')
            if snapshot(c)[0]!=local:raise ValueError('本机已修改，请重新检查差异')
            c.execute('pragma defer_foreign_keys=on')
            if (L.ROOT/'Database/mcp-access.json').exists():raise ValueError('拉取会改变项目归属，请先撤销单项目授权，再同步并重新授权')
            import plugins250
            if plugins250.installed():raise ValueError('请先撤销本机插件的项目授权，防止拉取后误授权')
            for t in (*INDEXES,*reversed(TABLES)):c.execute('delete from '+t)
            for t in TABLES:
                if t=='activity23':c.execute('delete from activity23')
                fields=columns(c,t)
                sql='insert into '+t+'('+','.join(fields)+') values('+','.join('?'*len(fields))+')'
                c.executemany(sql,([r[k] for k in fields] for r in data['rows'][t]))
            c.execute("update papers set status='待索引' where file!=''")
            c.execute('delete from journal_pending where pid in (select pid from journal_snapshots)')
            if c.execute('pragma foreign_key_check').fetchone():raise ValueError('关联校验失败')
            for name,src in incoming.items():
                dest=checked(name)
                dest.parent.mkdir(parents=True,exist_ok=True)
                old=temp/uuid.uuid4().hex if dest.exists() else None
                if old:shutil.copy2(dest,old)
                os.replace(src,dest);restored.append((dest,old))
                if old:
                    L.undo250.fs(c,'replaced',[name,digest(dest),Path(backup).name,digest(old)])
                else:L.undo250.created_file(c,dest,digest(dest))
            if not equivalent(json.loads(snapshot(c)[1]),data):raise ValueError('本机写入核验失败，已回滚')
            for r in c.execute("select p.id,p.title,p.file,m.name from papers p join memberships m on p.id=m.pid where p.file!='' and p.trash=0"):
                folder=L.folder(r['name'],c)
                link=folder/(str(r['id'])+'_'+re.sub(r'[\\/:*?"<>|\x00-\x1f]','_',r['title'])[:55]+'.pdf')
                pdf=checked(r['file'])
                if link.exists() and not link.samefile(pdf):
                    link=folder/(link.stem+'-'+r['file'][8:20]+'.pdf')
                if not link.exists():
                    os.link(pdf,link);created.append(link)
                    L.undo250.link_change(c,pdf,link,True)
        return backup
    except Exception:
        for link in reversed(created):link.unlink(missing_ok=True)
        for dest,old in reversed(restored):
            if old:os.replace(old,dest)
            else:dest.unlink(missing_ok=True)
        raise

def run(x):
    op=x.get('op')
    if op=='settings':return settings()
    if not LOCK.acquire(blocking=False):raise ValueError('已有同步任务在运行')
    try:
        cfg,password=credentials(x)
        prefs=L.ROOT/'Database/webdav.json'
        with httpx.Client(auth=(cfg['user'],password),follow_redirects=False,timeout=90,trust_env=False) as client:
            dav=Dav(client,cfg['address'])
            if op=='test':
                r=client.request('PROPFIND',cfg['address']+'/',headers={'Depth':'0'})
                if r.status_code not in (200,207):raise ValueError('目录不可用，HTTP '+str(r.status_code))
                store(prefs,cfg)
                return {'message':'连接成功，已保存设置。未上传文献。'}
            h,tag=dav.head()
            base=cfg['base'];remote=h.get('key','')
            with L.db() as c:
                c.execute('begin')
                local,raw,files,n=snapshot(c)
            action=('same' if local==remote else 'push' if not remote or base==remote
                    else 'pull' if base==local or not base and not n and not any(json.loads(raw)['rows'].values())
                    else 'conflict')
            state=dict(action=action,local=local,remote=remote,count=n,other=h.get('count',0),at=h.get('at',''),files=len(files))
            if op=='check':
                if action=='same':cfg.update(base=local,last=L.now())
                store(prefs,cfg);return state
            if x.get('local')!=local or x.get('remote')!=remote:raise ValueError('版本已变化，请重新检查差异')
            if op=='merge' and (action!='conflict' or not base):raise ValueError('无共同版本可合并')
            if op not in ('pull','push','merge') or action not in (op,'conflict') or (action=='conflict' and not x.get('resolve')):
                raise ValueError('请先确认同步方向')
            if op=='push':
                sent=dav.push(remote,tag,local,raw,files,n)
                result=dict(message=f'已上传 {n} 篇题录及 {sent} 个新增文件')
                cfg['base']=local
            else:
                if L.progress:raise ValueError('正在建立索引，请稍后再拉取')
                paused=L.paused;L.paused=True
                try:received,backup=dav.pull(remote,local,base if op=='merge' else '',raw)
                finally:L.paused=paused
                if op=='merge':result=dict(message=f'已在本机合并。再次检查并上传才能更新远端。原库备份在 {backup}')
                cfg['base']=remote
                result=dict(message=f'已拉取 {received} 个文件，原库备份在 {backup}')
            cfg['last']=L.now()
            store(prefs,cfg);return result
    except (httpx.HTTPError,httpx.InvalidURL) as exc:
        raise ValueError('WebDAV 连接失败，请检查地址、证书和网络') from None
    finally:LOCK.release()
