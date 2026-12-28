"""One library-wide undo step. Only the write connections of an explicit action
record changes. Never snapshot the search index, send the undo log to WebDAV,
or store credentials in the library. The UI is the only undo endpoint.
"""
from contextlib import contextmanager, ExitStack, closing
from functools import wraps
import json, os, re, sqlite3, threading, uuid, hashlib
from pathlib import Path
import library as L

# Source-of-truth tables only. Replay never executes SQL from a data row.
TABLES = """papers projects memberships marks slides attachments usage_log
 search_events citation_links identities note_styles favfolders favlinks event_names
 event_sources paper_versions merges240 chat_aliases group_names group_choices
 journal_snapshots journal_pending activity23""".split()
local = threading.local()
lock = threading.RLock()
prefs_step = {}
CONFLICT = '内容已被其他操作更改，未覆盖。请刷新后核对。'


def setup(c):
    c.execute('create table if not exists undo_step250(ticket text primary key,label text,stamp text)')
    c.execute('create table if not exists undo_rows250(seq integer primary key,t text,rid integer,b text,a text)')


def current():
    return getattr(local,'step',None)


@contextmanager
def step(label, token=None):
    if not label or current():
        yield
        return
    local.step=(token or uuid.uuid4().hex,label)
    try:yield
    finally:local.step=None


def operation(label):
    def decorate(f):
        @wraps(f)
        def invoke(*args,**kwargs):
            with step(label):return f(*args,**kwargs)
        return invoke
    return decorate


def inherit(f):
    """Carry one action across the citation pool, not into unrelated background jobs."""
    group=current()
    def invoke(arg):
        if not group:return f(arg)
        with step(group[1],group[0]):return f(arg)
    return invoke


def fields(c,t):
    return [r[1] for r in c.execute('pragma table_info('+t+')')]


def activate(c,group):
    if not c.execute('select 1 from undo_step250 where ticket=?',(group[0],)).fetchone():
        c.execute('delete from undo_rows250')
        c.execute('delete from undo_step250')
        c.execute('insert into undo_step250 values(?,?,?)',(*group,L.now()))


def capture(c):
    # TEMP triggers disappear on close. Rollbacks (including import previews)
    # also roll back their log, preserving the previous undo step.
    c.execute('pragma recursive_triggers=on')
    c.execute('create temp table edits250(t text,rid integer,b text,a text)')
    for table in TABLES:
        columns=fields(c,table)
        if not columns:continue
        def row(prefix):
            return 'json_array('+','.join(prefix+'."'+k.replace('"','""')+'"' for k in columns)+')'
        old,new=row('old'),row('new')
        for action,rid,b,a in [('insert','new','null',new),('delete','old',old,'null'),('update','old',old,new)]:
            when=(' when '+old+' is not '+new) if action=='update' else ''
            c.execute(f"""create temp trigger rec_{table}_{action} after {action} on main.{table}{when}
                         begin insert into edits250 values('{table}',{rid}.rowid,{b},{a});end""")


@contextmanager
def record(c):
    group=current()
    if not group:
        with c:yield
        return
    capture(c)
    previous=getattr(local,'rollback',None)
    with ExitStack() as rollback:
        local.rollback=rollback
        try:
            with c:
                yield
                if c.in_transaction and c.execute('select 1 from edits250 limit 1').fetchone():
                    # INSERT OR REPLACE can write an identical row. A retry of
                    # the same answer must not replace the last meaningful step.
                    changes={}
                    for t,i,b,a in c.execute('select * from edits250 order by rowid'):
                        k=t,i
                        changes[k]=(changes[k][0] if k in changes else b,a)
                    if any(b!=a for b,a in changes.values()):
                        activate(c,group)
                        c.execute('insert into undo_rows250(t,rid,b,a) select * from edits250 order by rowid')
            rollback.pop_all()
        finally:local.rollback=previous


def fs(c,kind,info,revert=None):
    if not current():return
    if revert:local.rollback.callback(revert)
    c.execute("insert into edits250 values(?,0,null,?)",('!'+kind,L.enc(info)))


def remove_empty(path):
    try:path.rmdir()
    except OSError:pass


def made_folder(c,path):
    fs(c,'dir',[str(path.relative_to(L.ROOT/'Projects'))],lambda:remove_empty(path))


def link_change(c,pdf,link,added):
    def reverse():
        if added:
            if link.is_file() and link.samefile(pdf):link.unlink()
        elif not link.exists():os.link(pdf,link)
    fs(c,'add' if added else 'detach',[pdf.name,link.relative_to(L.ROOT/'Projects').as_posix()],reverse)


def remove_links(c,i,p):
    r=c.execute('select file from papers where id=?',(i,)).fetchone()
    if not r or not r[0]:return
    pdf=L.ROOT/r[0]
    if not pdf.is_file():raise ValueError('原文缺失，无法安全调整项目链接')
    for f in L.folder(p).glob(str(i)+'_*.pdf'):
        if f.is_file() and not f.is_symlink() and f.samefile(pdf):
            f.unlink()
            link_change(c,pdf,f,False)


def created_file(c,p,sha):
    if current():fs(c,'new',[p.relative_to(L.ROOT).as_posix(),sha])


def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def project_path(name):
    path=L.ROOT/'Projects'/L.project(name.replace('\\','/'))
    if path.resolve()!=path.absolute() or not path.resolve().is_relative_to((L.ROOT/'Projects').resolve()):
        raise ValueError("项目路径异常，已停止撤销")
    return path


def reverse_file(c,kind,info,rb,clean,stash):
    if kind=='restore253':
        sha,name=info
        if not re.fullmatch('[0-9a-f]{64}',sha) or not re.fullmatch(r'原文撤销-[a-f0-9]{32}\.pdf',name):raise ValueError(CONFLICT)
        old=L.ROOT/'Backups'/name
        dest=L.ROOT/'Library'/(sha+'.pdf')
        if dest.exists() or old.resolve()!=old or not old.is_file() or digest(old)!=sha:raise ValueError(CONFLICT)
        old.rename(dest)
        rb.callback(dest.rename,old)
    elif kind=='dir':
        clean.append(project_path(info[0]))
    elif kind=='rmdir':
        path=project_path(info[0])
        path.mkdir(parents=True,exist_ok=True)
        rb.callback(remove_empty,path)
    elif kind=='move':
        old,new=map(project_path,info)
        if old.exists() or not new.is_dir():raise ValueError(CONFLICT)
        new.rename(old)
        rb.callback(old.rename,new)
    elif kind in ('add','detach'):
        name,rel=info
        if not re.fullmatch(r'[0-9a-f]{64}\.pdf',name) or not re.fullmatch(r'\d+_.+\.pdf',Path(rel).name):
            raise ValueError(CONFLICT)
        pdf=L.ROOT/'Library'/name
        link=project_path(rel)
        if not pdf.is_file() or pdf.is_symlink():raise ValueError(CONFLICT)
        if kind=='add':
            if not link.is_file() or not link.samefile(pdf):raise ValueError(CONFLICT)
            link.unlink()
            rb.callback(os.link,pdf,link)
        else:
            if link.exists():raise ValueError(CONFLICT)
            link.parent.mkdir(parents=True,exist_ok=True)
            os.link(pdf,link)
            rb.callback(link.unlink)
    elif kind in ('new','replaced'):
        import sync243
        rel,sha=info[:2]
        path=sync243.checked(rel)
        if kind=='new' and c.execute("""select 1 from papers where file=? union all
               select 1 from paper_versions where path=? union all select 1 from attachments where path=?""",
                                       (rel,rel,rel)).fetchone():return
        if not path.is_file() or digest(path)!=sha:raise ValueError(CONFLICT)
        dest=stash/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        if dest.exists() or not dest.resolve().is_relative_to(stash):raise ValueError(CONFLICT)
        path.rename(dest)
        rb.callback(dest.rename,path)
        if kind=='new' and re.fullmatch(r'Attachments/[a-f0-9]{32}\.pptx',rel):
            image=path.with_suffix('.png')
            if image.is_file() and not image.is_symlink():
                image.rename(dest.with_suffix('.png'))
                rb.callback(dest.with_suffix('.png').rename,image)
        if kind=='replaced':
            import shutil
            if not re.fullmatch(r'完整-\d{8}-\d{6}-\d{6}',info[2]):raise ValueError(CONFLICT)
            saved=L.ROOT/'Backups'/info[2]/rel
            if digest(saved)!=info[3]:raise ValueError(CONFLICT)
            shutil.copyfile(saved,path)
            rb.callback(path.unlink)
    else:raise ValueError('撤销信息不完整')


def reverse_row(c,t,i,b,a,columns,rebuild):
    if t not in TABLES:raise ValueError(CONFLICT)
    if t not in columns:columns[t]=fields(c,t)
    names=columns[t]
    now=c.execute(f'select * from {t} where rowid=?',(i,)).fetchone()
    before=json.loads(b) if b else None
    after=json.loads(a) if a else None
    if (now is None)!=(after is None) or any(v is not None and len(v)!=len(names) for v in (before,after)):
        raise ValueError(CONFLICT)
    if after:
        for key,v in zip(names,after):
            if now[key]==v:continue
            if t=='papers':
                # An indexer or translator can have finished in the meantime.
                if key=='status' or (key in ('zh_title','zh_source') and now['zh_source']!='手动校订'):continue
                if before and v==before[names.index(key)]:continue
            raise ValueError(CONFLICT)
    if t=='papers' and (not before or not after or before[names.index('file')]!=after[names.index('file')]):
        rebuild.add(i)
    if not before:
        c.execute(f'delete from {t} where rowid=?',(i,))
        if t=='search_events':c.execute('delete from event_names where eid=?',(now['eid'],))
    elif not after:
        c.execute(f"insert into {t}(rowid,{','.join(names)}) values(?{',?'*len(names)})",[i,*before])
    else:
        pairs=[(k,v) for k,v,z in zip(names,before,after) if v!=z]
        if pairs:
            c.execute(f"update {t} set "+','.join(k+'=?' for k,v in pairs)+' where rowid=?',
                      [v for k,v in pairs]+[i])


def preview(c):
    row=c.execute('select * from undo_step250').fetchone()
    if not row:return {}
    result=dict(row)
    if result['ticket'] in prefs_step:
        result['settings']=True
        result['sensitive']=prefs_step[result['ticket']][2]
    elif not c.execute('select 1 from undo_rows250').fetchone():return {}
    return result


def action(x):
    with lock, closing(sqlite3.connect(L.DB,timeout=25)) as c, ExitStack() as rb:
        c.row_factory=sqlite3.Row
        if not x.get('ticket'):return preview(c)
        c.execute('pragma foreign_keys=off')
        if hasattr(c,'setconfig'):c.setconfig(sqlite3.SQLITE_DBCONFIG_ENABLE_TRIGGER,False)
        c.execute('begin immediate')
        state=preview(c)
        if not state or x.get('ticket')!=state['ticket']:raise ValueError('上一步已变化，请重新查看')
        if state.get('sensitive') and not x.get('confirm'):raise ValueError('请确认恢复之前的授权设置')
        triggers=[]
        if not hasattr(c,'setconfig'):
            triggers=c.execute("select name,sql from sqlite_master where type='trigger'").fetchall()
            for name,_ in triggers:c.execute('drop trigger "'+name.replace('"','""')+'"')
        columns={};rebuild=set();files=[];clean=[]
        stash=L.ROOT/'Backups'/('撤销-'+uuid.uuid4().hex)
        for t,i,b,a in c.execute('select t,rid,b,a from undo_rows250 order by seq desc'):
            if t.startswith('!'):files.append((t[1:],json.loads(a)))
            else:reverse_row(c,t,i,b,a,columns,rebuild)
        for _,sql in triggers:c.execute(sql)
        for i in rebuild:
            for table in ('pages','scan_lines242','ocr_pages'):
                c.execute('delete from '+table+' where pid=?',(i,))
            c.execute("update papers set status='待索引' where id=? and file!=''",(i,))
        if rebuild or 'attachments' in columns or 'slides' in columns:
            c.execute("""delete from extras240 where asset not in
                (select 'a'||id from attachments union all select 's'||id from slides)""")
            c.execute("delete from files240 where asset not in (select 'a'||id from attachments union all select 's'||id from slides)")
            for table,prefix in [('attachments','a'),('slides','s')]:
                if table in columns:
                    for target in ('files240','extras240'):
                        c.execute(f"""update {target} set pid=(select pid from {table} where id=substr(asset,2))
                            where asset like '{prefix}%' and exists(select 1 from {table} where id=substr(asset,2))""")
        if c.execute('pragma foreign_key_check').fetchone():raise ValueError(CONFLICT)
        if 'projects' in columns and c.execute("""select 1 from memberships m where
              not exists (select 1 from projects p where p.name=m.name) limit 1""").fetchone():
            raise ValueError(CONFLICT)
        for k,info in files:reverse_file(c,k,info,rb,clean,stash)
        if state.get('settings'):restore_prefs(state['ticket'],rb)
        c.execute('delete from undo_step250')
        c.execute('delete from undo_rows250')
        c.commit()
        rb.pop_all()
        prefs_step.clear()
        for folder in clean:
            if folder!=L.ROOT/'Projects':remove_empty(folder)
        return state


# Settings may contain credentials. Keep the prior bytes only in this process,
# never in SQLite or a synced snapshot. Reject a stale restore.
def read_pref(path):
    if path=='pause':return L.paused
    if path.is_symlink():raise ValueError('设置文件不能是符号链接')
    return path.read_bytes() if path.is_file() else None


def write_pref(path,data):
    if path=='pause':
        L.paused=data
    elif data is None:path.unlink(missing_ok=True)
    else:
        tmp=path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
        try:
            tmp.write_bytes(data)
            tmp.replace(path)
        finally:tmp.unlink(missing_ok=True)


def restore_prefs(ticket,rb):
    old,after,_=prefs_step[ticket]
    if any(read_pref(p)!=b for p,b in after.items()):raise ValueError(CONFLICT)
    for p,data in old.items():
        if data!=after[p]:
            write_pref(p,data)
            rb.callback(write_pref,p,after[p])


LABELS=dict(move='移动或重命名主项目',batch='批量管理',update='编辑题录',mark='添加批注',
            unmark='删除批注',zh240='校订译名',retry240='重新翻译题名',retry='重新建立索引',
            folder='新建主项目',link='关联项目',create='添加题录',richSave='编辑阅读笔记',
            wordApply='导入 Word 笔记',merge240='合并文献',pause='调整后台任务',
            annual240='导入年度期刊表',upload='导入 PDF',commitDrop='拖入原文或附件',
            macSlide='导入幻灯片',theme='更改主题色',appearance243='更改外观')
PROJECTS=dict(createMain='新建主项目',removeMain='移除空主项目',renameMain='重命名主项目',createGroup='新建附属项目',
              renameGroup='调整附属项目',removeGroup='移除附属项目',assign='调整文献归属')


def label(a,x):
    op=x.get('op')
    if a=='projects':return PROJECTS.get(op)
    if a=='jcr253' and op=='refill':return '补齐期刊评分'
    if a=='jcr253' and op=='save':return '修改期刊设置'
    if a=='updates251' and op=='save':return '更改软件与钩子更新设置'
    if a=='fav' and op not in (None,'list','get'):return '更改收藏夹'
    if a=='bib' and 'content' in x:return '导入 BibTeX'
    if a=='importHistory' and x.get('preview_id'):return '导入历史足迹'
    if a=='slide' and x.get('action') in ('paste','powerpoint'):return '插入幻灯片'
    if a=='assistant243' and 'values' in x:return '更改助手设置'
    if a=='widths242' and 'values' in x:return '调整栏宽'
    if a=='access243' and op=='apply':return '调整助手授权'
    if a=='v250':return dict(install='安装插件',revoke='撤销插件授权',saveModel='更改模型配置').get(op)
    if a=='webdav243' and op not in ('settings',None):return 'WebDAV 本地数据与设置'
    if a=='update' and 'trash' in x.get('values',{}):
        return '移入回收站' if x['values']['trash'] else '恢复文献'
    return LABELS.get(a)


@contextmanager
def desktop(a,x):
    name=label(a,x)
    if not name:
        yield
        return
    paths=dict(updates251=['updates251.json'],appearance243=['appearance.json','theme-color.txt'],theme=['theme-color.txt'],
               widths242=['column-widths.json'],assistant243=['assistant.json'],
               annual240=['journal-editions.sqlite3'],webdav243=['webdav.json'],
               access243=['mcp-access.json','codex.disabled','full-access.enabled'])
    if a=='move' or a=='projects' and x.get('op')=='renameMain':
        paths[a]=['plugins250.json','mcp-access.json']
    if a=='v250':paths[a]=['model250.json' if x['op']=='saveModel' else 'plugins250.json']
    items=[L.ROOT/'Database'/n for n in paths.get(a,[])]
    if a=='jcr253' and x.get('op')=='save':
        import jcr253
        items=[jcr253.config(),jcr253.local()/'api.bin']
    if a=='pause':items=['pause']
    if a=='access243':
        import access243
        items.extend(access243._home()/n for n in ('config.toml','hooks.json'))
    group=None
    # Multi-file PDF import is one UI gesture, even though HTTP transfers are separate.
    if a in ('upload','slide','richSave') and re.fullmatch('[a-f0-9]{32}',str(x.get('gesture',''))):
        group=('upload-' if a=='upload' else 'ppt-')+x['gesture']
    with lock, step(name,group):
        before={p:read_pref(p) for p in items}
        yield
        after={p:read_pref(p) for p in items}
        if before!=after:
            with closing(sqlite3.connect(L.DB,timeout=25)) as c,c:
                c.execute('begin immediate')
                activate(c,current())
                sensitive=a in ('jcr253','access243','v250','move','projects','assistant243','webdav243')
                prefs_step.clear()
                prefs_step[current()[0]]=(before,after,sensitive)
        elif not items:
            with closing(sqlite3.connect(L.DB,timeout=25)) as c:
                if c.execute('select 1 from undo_step250 where ticket=?',(current()[0],)).fetchone():
                    prefs_step.clear()
