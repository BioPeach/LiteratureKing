"""Windows release checks. No repository credentials or assistant requests are used."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from urllib.parse import urljoin, urlsplit
import zipfile

if __name__ == '__main__':
    # Copied together into a private job directory. This process never imports the app.
    sys.path.insert(0,str(Path(__file__).resolve().parent))
import version_backup as vb

REPO='BioPeach/LiteratureKing'
LATEST=f'https://api.github.com/repos/{REPO}/releases/latest'
HOSTS={'api.github.com','github.com','release-assets.githubusercontent.com','objects.githubusercontent.com'}
EXE='我是文献大王.exe'
DEFAULT=dict(check=True,autoInstall=False,autoHook=False)
MAX=1024**3
LOCK=threading.RLock()
busy=False
live=None
message=''
progress=0


def semver(s):
    if not isinstance(s,str) or not re.fullmatch(r'(?:0|[1-9]\d{0,5})(?:\.(?:0|[1-9]\d{0,5})){2}',s):
        raise ValueError('版本号无效')
    return tuple(map(int,s.split('.')))


def read(path):
    try:
        v=json.loads(path.read_text('utf8'))
        if isinstance(v,dict):return v
    except (ValueError,OSError):pass
    return {}


def write(path,obj):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    try:
        tmp.write_text(json.dumps(obj,ensure_ascii=False),'utf8')
        os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)


def prefs(root):
    p=root/'Database/updates251.json'
    if not p.exists():return DEFAULT.copy()
    d=read(p)
    return {k:d.get(k) is True for k in DEFAULT}


def remote_url(url):
    v=urlsplit(url)
    if v.scheme!='https' or v.netloc not in HOSTS or '\\' in url or '#' in url:
        raise ValueError('更新地址不受信任')
    return url


def run_pinned(root):
    """Only on a hook invocation after a user opted out. No update requests here."""
    if prefs(root)['autoHook']:return
    import importlib.util
    import runpy
    pin=root/'PinnedHook'
    info=read(pin/'manifest.json')
    for name in ('hook.py','assist243.py'):
        path=pin/name
        if not path.is_file() or vb.digest(path)!=info.get('hashes',{}).get(name):
            raise SystemExit('保留的钩子校验失败，请在软件中检查更新设置')
    sys._lk_pinned=True
    spec=importlib.util.spec_from_file_location('assist243',pin/'assist243.py')
    module=importlib.util.module_from_spec(spec)
    sys.modules['assist243']=module
    spec.loader.exec_module(module)
    runpy.run_path(str(pin/'hook.py'),run_name='__main__')
    raise SystemExit()


def fetch(url,limit,sink=None):
    """Only the fixed repository endpoints and HTTPS asset redirects are allowed."""
    import httpx
    with httpx.Client(timeout=httpx.Timeout(50,connect=12),trust_env=False,
                      headers={'User-Agent':'LiteratureKing-Updater','Accept-Encoding':'identity'}) as client:
        for _ in range(5):
            with client.stream('GET',remote_url(url)) as response:
                if response.is_redirect:
                    url=urljoin(url,response.headers['location'])
                    continue
                if response.status_code!=200:raise ValueError('GitHub 暂不可用，请稍后再试')
                size=0
                result=bytearray()
                for chunk in response.iter_bytes(256*1024):
                    size+=len(chunk)
                    if size>limit:raise ValueError('下载内容超过预期大小')
                    if sink:sink(chunk)
                    else:result.extend(chunk)
                return bytes(result)
        raise ValueError('更新地址跳转次数过多')


def release(meta):
    tag=meta['tag_name']
    if meta['draft'] is not False or meta['prerelease'] is not False or not tag.startswith('v'):
        raise ValueError('仅支持正式版')
    ver=tag[1:]
    if semver(ver)<=semver(vb.VERSION):return {'version':ver}
    name='LiteratureKing-'+ver+'-Windows-x64.zip'
    base=f'https://github.com/{REPO}/releases/download/{tag}/'
    def asset(filename):
        candidates=[a for a in meta['assets'] if a['name']==filename]
        if len(candidates)!=1:raise ValueError('新版尚未提供完整的 Windows 包和校验清单')
        a=candidates[0]
        if a['browser_download_url']!=base+filename or a.get('state')!='uploaded':
            raise ValueError('不是本仓库的已发布文件')
        if not re.fullmatch('sha256:[a-f0-9]{64}',a.get('digest') or ''):
            raise ValueError('新版缺少 GitHub 文件摘要，已停止更新')
        if type(a['size'])!=int or not 0<a['size']<=MAX:raise ValueError('文件大小异常')
        return dict(url=base+filename,sha=a['digest'][7:],size=a['size'])
    return dict(version=ver,name=name,**asset(name),sums=asset('SHA256SUMS.txt'))


def download(root,info):
    global progress
    check=info['sums']
    listing=fetch(check['url'],65536)
    if len(listing)!=check['size'] or hashlib.sha256(listing).hexdigest()!=check['sha']:
        raise ValueError('校验清单不匹配')
    matches=[s.split() for s in listing.decode('utf-8-sig').splitlines() if s.endswith(info['name'])]
    if matches!=[[info['sha'],info['name']]]:raise ValueError('发布者清单与 GitHub 摘要不符')
    folder=root/'Updates'
    folder.mkdir(exist_ok=True)
    if shutil.disk_usage(folder).free < info['size']*3:raise ValueError('磁盘空间不足')
    final=folder/info['name']
    temp=folder/(uuid.uuid4().hex+'.part')
    try:
        sha=hashlib.sha256()
        with temp.open('xb') as stream:
            def receive(data):
                global progress
                stream.write(data);sha.update(data)
                progress=stream.tell()*100//info['size']
            fetch(info['url'],info['size'],receive)
        if temp.stat().st_size!=info['size'] or sha.hexdigest()!=info['sha']:
            raise ValueError('安装包不完整或校验失败')
        os.replace(temp,final)
    finally:temp.unlink(missing_ok=True)


def status(root):
    with LOCK:
        cached=read(root/'Updates/check.json')
        info=live or cached
        ver=info.get('version','')
        try:available=semver(ver)>semver(vb.VERSION)
        except ValueError:available=False
        settings=prefs(root)
        pin=read(root/'PinnedHook/manifest.json')
        hook=vb.VERSION if settings['autoHook'] else pin.get('version',vb.VERSION)
        ready=bool(available and (root/'Updates'/('LiteratureKing-'+ver+'-Windows-x64.zip')).is_file()
                   and info.get('verified'))
        text=message or cached.get('message','')
        if busy and progress:text='正在下载 · '+str(progress)+'%'
        if not busy and ver and not available and not cached.get('error'):text='已是最新版 · V'+vb.VERSION
        return dict(**settings,version=vb.VERSION,hookVersion=hook,available=available,ready=ready,
                    message=text,busy=busy,lastCheck=cached.get('when',''),
                    lastInstall=read(root/'Updates/result.json').get('result',''))


def run_check(root,manual_download=False):
    global busy,message,live,progress
    cache=root/'Updates/check.json'
    old=read(cache)
    stamp=datetime.datetime.now()
    data=dict(at=time.time(),when=stamp.strftime('%Y-%m-%d %H:%M'))
    try:
        current=release(json.loads(fetch(LATEST,2**20)))
        ver=current['version']
        data.update(version=ver)
        text='已是最新版 · V'+vb.VERSION
        if 'name' in current:
            path=root/'Updates'/current['name']
            ready=path.is_file() and path.stat().st_size==current['size'] and vb.digest(path)==current['sha']
            if not ready and (manual_download or prefs(root)['autoInstall']):
                message='正在核对并下载 V'+ver
                download(root,current);ready=True
            current['verified']=data['verified']=ready
            text=('已下载并校验 V' if ready else '发现新版本 V')+ver
        with LOCK:
            live=current;message=data['message']=text
    except Exception as error:
        text=str(error) if type(error) is ValueError and len(str(error))<64 else '无法连接 GitHub 或解析发布信息，请稍后重试（'+type(error).__name__+'）'
        data={**old,**data,'message':text,'error':True}
        with LOCK:message=text;live=None
    finally:
        try:write(cache,data)
        finally:
            with LOCK:busy=False;progress=0


def start(root,op='auto'):
    global busy,message
    with LOCK:
        if busy:return
        if op=='auto':
            if not prefs(root)['check']:return
            stamp=read(root/'Updates/check.json').get('at',0)
            if isinstance(stamp,(float,int)) and 0<=time.time()-stamp<86400:return
        busy=True;message='正在检查 GitHub 正式版…'
        threading.Thread(target=run_check,args=(root,op=='download'),daemon=True).start()


def background(root):
    def watch():
        for job in (root/'Updates').glob('job-*'):
            if (re.fullmatch('job-[a-z0-9_]{8}',job.name) and (job/'finished').is_file()
                    and not job.is_symlink() and not job.is_junction()
                    and job.resolve().is_relative_to(root.resolve()/'Updates')):
                shutil.rmtree(job,ignore_errors=True)
        while True:
            start(root)
            time.sleep(3600)
    threading.Thread(target=watch,daemon=True).start()


def api(root,x):
    op=x.get('op','status')
    if op=='save':
        if not all(type(x.get(k)) is bool for k in DEFAULT) or (x['autoInstall'] and not x['check']):
            raise ValueError('请核对更新选项')
        old=prefs(root)
        write(root/'Database/updates251.json',{k:x[k] for k in DEFAULT})
        if x['autoInstall'] and not old['autoInstall'] and status(root)['available'] and not status(root)['ready']:
            start(root,'download')
    elif op in ('check','download'):start(root,op)
    elif op!='status':raise ValueError('未知更新操作')
    return status(root)


# Only program components may ever be promoted. Never unpack into the library.
PROGRAM=('Sources','_runtime','tools','KingTools.exe','Codex.cmd','使用说明.pdf',
         'NOTICE.txt','LICENSE','examples','plugins.md','upgrade.md',
         'history-import.md','projects-and-undo.md',EXE)
REQUIRED=(EXE,'KingTools.exe','Sources/hook.py','Sources/assist243.py','Sources/version_backup.py',
          'Sources/update251.py','Sources/king.py','Sources/ui.html','tools/python/python.exe','_runtime/ui.html')


def extract(archive,stage,version,sha):
    if semver(version)<=semver(vb.VERSION) or vb.digest(archive)!=sha:raise ValueError('拒绝降级或校验不符的程序包')
    prefix='LiteratureKing-'+version
    seen=set()
    total=0
    with zipfile.ZipFile(archive) as z:
        if len(z.filelist)>40000:raise ValueError('安装包条目过多')
        for entry in z.infolist():
            parts=entry.filename.rstrip('/').split('/')
            if (len(parts)<2 or parts[0]!=prefix or any(
                k in ('','.','..') or k.endswith(('.',' ')) or re.search(r'[\\:*?"<>|\x00-\x1f]',k)
                or re.fullmatch(r'(?i)(con|nul|prn|aux|com\d|lpt\d)(\..*)?',k) for k in parts)
                or (entry.external_attr>>16)&0o170000==0o120000 or entry.external_attr&0x400):
                raise ValueError('安装包包含异常路径')
            rel='/'.join(parts[1:])
            if rel.casefold() in seen:raise ValueError('检查到重名文件')
            seen.add(rel.casefold())
            if (parts[1] not in (*PROGRAM,'Example','metadata_fields.py','Install.cmd')
                    and not re.fullmatch(r'\d+\.\d+\.\d+\.md',rel)):
                raise ValueError('安装包包含意外目录')
            if entry.is_dir():continue
            total+=entry.file_size
            if total>4*MAX:raise ValueError('安装包展开过大')
            dest=stage/rel
            if not dest.resolve().is_relative_to(stage.resolve()):raise ValueError('安装路径无效')
            dest.parent.mkdir(parents=True,exist_ok=True)
            with z.open(entry) as src,dest.open('xb') as dst:shutil.copyfileobj(src,dst,1024*1024)
    for rel in REQUIRED:
        if not (stage/rel).is_file():raise ValueError('缺少必要组件')
    if not re.search(r"(?m)^VERSION\s*=\s*['\"]"+re.escape(version)+r"['\"]\s*$",
                     (stage/'Sources/version_backup.py').read_text('utf8')):
        raise ValueError('安装包版本不一致')


def plan(root,stage,version):
    private=(root/'app/bridge.py').is_file() and not (root/'KingTools.exe').is_file()
    current=root/('app' if private else 'Sources')
    items=[p for p in (*PROGRAM,version+'.md') if (stage/p).exists()]
    if private:
        # Keep a personal Python bridge, its original registration and local migration code.
        items=[p for p in ('_runtime','Sources','tools/python',EXE)]
        (root/'tools').mkdir(exist_ok=True)
        shutil.copytree(current,stage/'app',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        for p in (stage/'Sources').glob('*.py'):
            if p.name!='upgrade.py':shutil.copy2(p,stage/'app'/p.name)
        items.insert(0,'app')
    pin=root/'PinnedHook'
    if not prefs(root)['autoHook']:
        # Capture the exact hook and prompt rules, never an authorization or user file.
        if not pin.exists() or read(pin/'manifest.json').get('version')==vb.VERSION:
            out=stage/'PinnedHook';out.mkdir()
            hashes={}
            for file in ('hook.py','assist243.py'):
                shutil.copy2(current/file,out/file)
                hashes[file]=vb.digest(out/file)
            write(out/'manifest.json',dict(version=vb.VERSION,hashes=hashes))
            items.insert(0,'PinnedHook')
    elif pin.exists():items.insert(0,'PinnedHook') # move old pin to backup only
    return items


def promote(root,stage,items,backup,check):
    steps=[]
    try:
        for rel in items:
            old=root/rel
            if old.is_symlink() or old.is_junction() or not old.resolve().is_relative_to(root.resolve()):
                raise ValueError('安装目录存在重定向')
            saved=backup/rel
            saved.parent.mkdir(parents=True,exist_ok=True)
            had=old.exists()
            if had:old.rename(saved)
            steps.append((rel,had))
            if (stage/rel).exists():(stage/rel).rename(old)
        check()
    except BaseException:
        for rel,had in reversed(steps):
            if (root/rel).exists():(root/rel).rename(stage/rel)
            if had:(backup/rel).rename(root/rel)
        raise


def helper(root,job):
    """Start a trusted, small, independent interpreter so Windows can replace locked binaries."""
    personal=root/'.venv/Scripts/python.exe'
    if (root/'app/bridge.py').is_file() and personal.is_file() and not (root/'KingTools.exe').exists():
        python=personal
        src=root/'app'
    else:
        src=root/'Sources'
        for file in (root/'tools/python').iterdir():
            if file.is_file() and (file.suffix in ('.dll','.pyd','.zip','._pth') or file.name=='python.exe'):
                shutil.copy2(file,job/file.name)
        python=job/'python.exe'
    for file in ('version_backup.py','update251.py'):shutil.copy2(src/file,job/file)
    if not python.is_file():raise ValueError('未找到更新运行环境')
    return [str(python),'-I','-S','-B','-X','utf8',str(job/'update251.py')]


def schedule(root,restart):
    """Re-read release metadata after a restart, never trust configuration for a path or hash."""
    global busy
    with LOCK:
        if busy or not status(root)['ready']:raise ValueError('请先检查并下载新版')
        info=live if live and live.get('verified') else release(json.loads(fetch(LATEST,2**20)))
        if 'name' not in info:raise ValueError('该版本已撤回，请重新检查')
        archive=root/'Updates'/info['name']
        if not archive.is_file() or archive.stat().st_size!=info['size']:raise ValueError('请重新下载新版')
        job=Path(tempfile.mkdtemp(prefix='job-',dir=root/'Updates'))
        cmd=helper(root,job)
        clean={k:v for k,v in os.environ.items() if not k.startswith(('_PYI','_MEIPASS'))}
        subprocess.Popen([*cmd,str(os.getpid()),info['version'],info['sha'],str(int(restart))],
                         cwd=job,creationflags=subprocess.CREATE_NO_WINDOW,close_fds=True,env=clean)
        busy=True


def worker():
    import ctypes
    job=Path(__file__).resolve().parent
    if not job.name.startswith('job-') or job.parent.name!='Updates':raise ValueError('无效更新任务')
    root=job.parent.parent
    pid,version,sha,restart=sys.argv[1:]
    result=job.parent/'result.json'
    archive=job.parent/('LiteratureKing-'+version+'-Windows-x64.zip')
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.restype=ctypes.c_void_p
    kernel.CreateMutexW.restype=ctypes.c_void_p
    handle=kernel.OpenProcess(0x100000,False,int(pid))
    if handle:
        handle=ctypes.c_void_p(handle)
        if kernel.WaitForSingleObject(handle,45000)!=0:raise ValueError('软件尚未退出')
        kernel.CloseHandle(handle)
    guard=kernel.CreateMutexW(None,False,mutex_name(root))
    if not guard or ctypes.get_last_error()==183:raise RuntimeError('程序仍在运行')
    try:
        if desktop_active(root):raise ValueError('应用已重新打开')
        if (root/'Database/app-version.txt').read_text('ascii').strip()!=vb.VERSION:raise ValueError('版本已变化')
        stage=job/'package'
        extract(archive,stage,version,sha)
        def diagnose(where):
            subprocess.run([str(where/EXE),'--diagnose'],cwd=where,timeout=120,
                           creationflags=subprocess.CREATE_NO_WINDOW,check=True)
        diagnose(stage)
        items=plan(root,stage,version)
        vb.snapshot(root,root)
        backup=root/'Backups'/('program-'+vb.VERSION+'-'+uuid.uuid4().hex)
        backup.mkdir()
        if desktop_active(root):raise ValueError('应用正在使用')
        promote(root,stage,items,backup,lambda:diagnose(root))
        write(result,dict(result='已更新至 V'+version))
        archive.unlink(missing_ok=True)
        (job.parent/'check.json').unlink(missing_ok=True)
    except Exception:
        write(result,dict(result='安装失败，请退出占用程序后重新检查更新。备份保留在 Backups。'))
    finally:
        kernel.CloseHandle(ctypes.c_void_p(guard))
        if restart=='1':subprocess.Popen([str(root/EXE)],cwd=root)
        (job/'finished').touch()


def mutex_name(root):
    return 'Local\\LKUpdating'+hashlib.sha256(str(root.resolve()).casefold().encode()).hexdigest()[:20]


def active(root):
    return mutex_open(mutex_name(root))


def desktop_active(root):
    if (root/'app/bridge.py').is_file() and not (root/'KingTools.exe').exists():
        return mutex_open('Local\\LiteratureKingDesktop1')
    return mutex_open('Local\\LKShare242'+hashlib.sha256(str(root).encode()).hexdigest()[:16])


def mutex_open(name):
    import ctypes
    k=ctypes.WinDLL('kernel32')
    k.OpenMutexW.restype=ctypes.c_void_p
    h=k.OpenMutexW(0x100000,False,name)
    if h:k.CloseHandle(ctypes.c_void_p(h))
    return bool(h)


if __name__=='__main__':worker()
