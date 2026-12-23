"""App and installer share Codex access management. Never edit an unrelated registration."""
from contextlib import closing
from pathlib import Path
import datetime, hashlib, json, os, re, secrets, shlex, sqlite3, sys, threading, tomllib
import library as L

LOCK = threading.RLock()
FLAGS = ('auto', 'record', 'pages', 'online', 'context', 'chat')

def _command(root, action, binding=''):
    if sys.platform == 'darwin':
        exe, args = sys.executable, [action]
    elif (root/'KingTools.exe').is_file() or not (root/'app/bridge.py').is_file():
        exe, args = str(root/'KingTools.exe'), [action]
    else:
        exe = str(root/'.venv/Scripts/python.exe')
        script = root/'app'/('hook.py' if action == '--hook' else 'bridge.py')
        if not Path(exe).is_file() or not script.is_file():
            raise ValueError('请先完成安装，再在安装目录启动应用')
        args = ['-X','utf8',str(script)] + ([action] if binding else [])
    if binding:
        args.append(binding)
    if any(c in str(root) for c in '\r\n"') or (os.name == 'nt' and any(c in str(root) for c in '%!$&^' + chr(96))):
        raise ValueError('安装路径含特殊命令字符，无法配置')
    return exe,args

def _quote(s):
    return json.dumps(s, ensure_ascii=False)

def _hook(root, binding=''):
    exe,args = _command(root, '--hook', binding)
    if sys.platform == 'darwin':
        return shlex.join([exe,*args])
    return ' '.join('"'+s+'"' if idx == 0 or s.endswith('.py') else s for idx,s in enumerate([exe,*args]))

def block(root,binding='',auto=False):
    exe,args = _command(root,'--mcp',binding)
    text = '[mcp_servers.literature_king]\ncommand = '+_quote(exe)+'\nargs = '+_quote(args)+'\n'
    if not binding:
        return text+'startup_timeout_sec = 60\ntool_timeout_sec = 300\n'
    text += 'default_tools_approval_mode = "prompt"\n'
    if auto:
        for event in ('UserPromptSubmit','Stop'):
            text += '[[hooks.'+event+']]\nhooks = [{type="command", command='+_quote(_hook(root,binding))+', timeout=15}]\n'
    return text

def _home():
    return Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')

def _own(root, reg):
    if not reg:
        return False
    try:
        exe,args=_command(root,'--mcp')
    except ValueError:
        return False
    return reg.get('command') == exe and reg.get('args') == args

def global_config(root, enable):
    """Only replace our verified block. Preserve unrelated text, comments and hooks."""
    if sys.platform != 'win32':
        raise ValueError('个人全库自动配置仅支持 Windows')
    if not (root/'Database/answer.key').is_file():
        raise ValueError('请先完成安装')
    home=_home()
    home.mkdir(parents=True,exist_ok=True)
    files=[home/'config.toml',home/'hooks.json']
    def snapshot():
        return [p.read_bytes() if p.exists() else None for p in files]
    old=snapshot()
    t=(old[0] or b'').decode('utf-8-sig')
    j=json.loads((old[1] or b'{"hooks":{}}').decode('utf-8-sig'))
    conf=tomllib.loads(t)
    reg=conf.get('mcp_servers',{}).get('literature_king')
    if reg is not None and not _own(root,reg):
        raise ValueError('已存在其他同名 MCP 配置，未做改动，请先检查')
    if enable and conf.get('hooks'):
        raise ValueError('发现已有内联钩子，请先核对冲突')
    if enable and reg is None:
        t=t.rstrip()+'\n\n'+block(root)
    if not enable and reg is not None:
        match=re.search(r'(?ms)^[ \t]*\[mcp_servers\.literature_king\][ \t]*\r?\n.*?(?=^[ \t]*\[|\Z)',t)
        if not match or set(reg)-{'command','args','startup_timeout_sec','tool_timeout_sec'}:
            raise ValueError('存在自定义 MCP 设置，请手动移除后重试')
        t=t[:match.start()]+t[match.end():]
    after=tomllib.loads(t)
    if not enable:
        if 'mcp_servers' in conf:conf['mcp_servers'].pop('literature_king',None)
        for obj in (conf,after):
            if obj.get('mcp_servers')=={}:del obj['mcp_servers']
        if conf != after:
            raise ValueError('未能单独移除文献库配置，已取消')
    cmd=_hook(root)
    legacy=cmd.split('"',2)
    variants={cmd}
    if len(legacy)==3 and ' ' not in legacy[1]:
        variants.add(legacy[1]+legacy[2])
    for event in ('UserPromptSubmit','Stop'):
        groups=j.setdefault('hooks',{}).setdefault(event,[])
        present=False
        for group in list(groups):
            for h in list(group.get('hooks',[])):
                c=h.get('command','')
                if c in variants:
                    present=True
                    if not enable:group['hooks'].remove(h)
                elif enable and 'kingtools.exe' in c.lower():
                    raise ValueError('其他安装目录已配置文献钩子')
            if not group.get('hooks') and set(group)=={'hooks'}:
                groups.remove(group)
        if enable and not present:
            groups.append({'hooks':[dict(type='command',command=cmd,timeout=15)]})
        if not groups:j['hooks'].pop(event)
    dest=home/('king-backup-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    dest.mkdir()
    for p,original in zip(files,old):
        if original is not None:(dest/p.name).write_bytes(original)
    if snapshot()!=old:raise ValueError('Codex 配置刚被更改，请重试')
    done=[]
    marker=root/'Database/full-access.enabled'
    try:
        for p,original,data in zip(files,old,[t,json.dumps(j,ensure_ascii=False,indent=2)]):
            tmp=dest/(p.name+'.new')
            tmp.write_text(data,encoding='utf8',newline='\n')
            tmp.replace(p)
            done.append((p,original))
        disabled=root/'Database/codex.disabled'
        if enable:
            marker.write_text('enabled','ascii')
            disabled.unlink(missing_ok=True)
        else:
            disabled.write_text('disabled','ascii')
            marker.unlink(missing_ok=True)
    except Exception:
        for p,b in done:
            if b is None:p.unlink(missing_ok=True)
            else:p.write_bytes(b)
        raise
    return dest

def _data():
    p=L.ROOT/'Database/mcp-access.json'
    if not p.exists():return {}
    data=json.loads(p.read_text('utf8'))
    if not re.fullmatch('[a-f0-9]{32}',data.get('binding','')):raise ValueError('项目授权文件格式有误')
    return data

def status():
    root=L.ROOT
    data=_data()
    full=(root/'Database/full-access.enabled').exists()
    if sys.platform=='win32' and not full and not data and (root/'app/bridge.py').is_file():
        p=_home()/'config.toml'
        if p.is_file():
            full=_own(root,tomllib.loads(p.read_text('utf-8-sig')).get('mcp_servers',{}).get('literature_king'))
    with closing(sqlite3.connect(L.DB.as_uri()+'?mode=ro',uri=True)) as c:
        names=[n for n, in c.execute('select name from projects order by name')]
    return dict(mode='project' if data else ('full' if full else 'off'), projects=names,
                project=data.get('project',''), flags={k:data.get(k) is True for k in FLAGS},
                revision=hashlib.sha256(_quote([data,full]).encode()).hexdigest(), windows=sys.platform=='win32')

def manage(x):
    with LOCK:
        state=status()
        if x.get('op')=='status':return state
        if x.get('revision')!=state['revision']:raise ValueError('授权已变化，请重新打开设置')
        root=L.ROOT
        if x.get('op')=='copy' and state['mode']=='project':
            data=_data()
            return dict(text=block(root,data['binding'],data.get('auto')))
        if x.get('op')!='apply' or x.get('confirm') is not True:raise ValueError('请先确认授权范围')
        if not (root/'Database/answer.key').is_file():raise ValueError('请先完成安装')
        if sys.platform=='win32' and not ((root/'KingTools.exe').is_file() or (root/'app/bridge.py').is_file()):
            raise ValueError('请先完成安装')
        access=root/'Database/mcp-access.json'
        mode=x.get('mode')
        if mode not in ('off','full','project'):raise ValueError('无效的授权范围')
        if mode=='project':
            import assist243
            if assist243.config()['harness']:raise ValueError('请先关闭并保存 Harness 全库授权')
            flags=x.get('flags')
            if x.get('project') not in state['projects']:raise ValueError('请先选择已有的项目')
            if not isinstance(flags,dict) or any(type(flags.get(k)) is not bool for k in FLAGS):
                raise ValueError('请检查权限选项')
            data={k:flags[k] for k in FLAGS}
            if data['auto']:data['record']=False
            else:data.update(online=False,context=False,chat=False)
            data.update(project=x['project'],binding=secrets.token_hex(16))
            block(root,data['binding'],data['auto'])
            tmp=access.with_suffix('.'+data['binding']+'.tmp')
            try:
                tmp.write_text(_quote(data),'utf8')
                if state['mode']=='full':global_config(root,False)
                tmp.replace(access)
            finally:tmp.unlink(missing_ok=True)
        else:
            if mode=='full' or state['mode']=='full':global_config(root,mode=='full')
            access.unlink(missing_ok=True)
        return status()
