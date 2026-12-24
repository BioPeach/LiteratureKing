"""Classification is editable independently of the original citation record."""
import library as L
import undo250 as undo


def setup(c):
    c.execute("""create table if not exists group_names(
        project text not null,name text not null,primary key(project,name))""")
    c.execute("""create table if not exists group_choices(
        pid integer references papers(id) on delete cascade, project text not null,
        name text not null, enabled integer not null check(enabled in (0,1)),
        primary key(pid,project,name))""")
    c.execute("create index if not exists group_index on group_choices(project,name,pid)")
    # Keep the old view name for the search, hit rail, details and sidebar.
    c.execute("""create view if not exists auto_groups as
        select distinct l.pid,e.project,coalesce(a.label,t.name) name
        from citation_links l join search_events e using(eid) join event_names t using(eid)
        left join chat_aliases a on a.project=e.project and a.original=t.name""")
    if 'group_choices' not in c.execute("select sql from sqlite_master where name='chats240'").fetchone()[0]:
        c.execute("drop view chats240")
        c.execute("""create view chats240 as
            select a.pid,a.project,a.name from auto_groups a
            join memberships m on m.pid=a.pid and m.name=a.project
            where not exists (select 1 from group_choices g
              where (g.pid,g.project,g.name)=(a.pid,a.project,a.name))
            union
            select g.pid,g.project,g.name from group_choices g
            join memberships m on m.pid=g.pid and m.name=g.project where g.enabled=1""")


def counts(c):
    return [list(row) for row in c.execute("""with active as
        (select project,name,count(*) n from chats240 join papers on id=pid
         where trash=0 group by project,name)
        select project,name,n from active union all
        select project,name,0 from group_names g where not exists
        (select 1 from active a where a.project=g.project and a.name=g.name)
        order by 1,2""")]


def require(c, name):
    n=L.project(name)
    if not c.execute("select 1 from projects where name=?",(n,)).fetchone():
        raise ValueError("主项目已变化，请刷新")
    return n


def group_name(s):
    import chat240
    if not chat240.valid(s) or any(ord(k)<32 for k in s):
        raise ValueError("请填写 1 至 160 个字符的附属项目名，不能包含链接、文件路径或对话标识")
    return s.strip()


def exists(c,p,n):
    return bool(c.execute("""select 1 from group_names where project=? and name=?
        union all select 1 from chats240 where project=? and name=? limit 1""",(p,n,p,n)).fetchone())


def choose(c,i,p,n,yes):
    c.execute("""insert into group_choices values(?,?,?,?) on conflict(pid,project,name)
                 do update set enabled=excluded.enabled""",(i,p,n,int(yes)))


def detach(c,i,p,names=None):
    if not c.execute("select 1 from memberships where pid=? and name=?",(i,p)).fetchone():return
    # Removing a parent must not resurrect its old automatic groups on a later re-add.
    if names is None:names=[r[0] for r in c.execute("select name from chats240 where pid=? and project=?",(i,p))]
    for name in names:
        choose(c,i,p,name,False)
    undo.remove_links(c,i,p)
    c.execute("delete from memberships where pid=? and name=?",(i,p))


def checked(c,ids):
    if not isinstance(ids,list) or not ids or any(type(i)!=int or i<1 for i in ids):
        raise ValueError("请先选择文献")
    ids=list(dict.fromkeys(ids))
    if c.execute("select count(*) from papers where trash=0 and id in (select value from json_each(?))",
                 (L.enc(ids),)).fetchone()[0]!=len(ids):
        raise ValueError("部分文献已移除，请刷新后重选")
    return ids


def selection(c,ids):
    ids=checked(c,ids)
    args=(L.enc(ids),)
    main=[list(r) for r in c.execute("""select name,count(*) from memberships
            where pid in (select value from json_each(?)) group by name""",args)]
    sub=[list(r) for r in c.execute("""select project,name,count(*) from chats240
            where pid in (select value from json_each(?)) group by project,name""",args)]
    return dict(main=main,sub=sub)


def assign(c,x):
    ids=checked(c,x['ids'])
    main={require(c,p):v for p,v in x.get('main',[])}
    sub={(require(c,p),group_name(n)):v for p,n,v in x.get('sub',[])}
    if not (main or sub) or any(type(v)!=bool for v in [*main.values(),*sub.values()]):
        raise ValueError('请选择需要调整的项目')
    if 'create' in x:
        p,n=x['create']
        p,n=require(c,p),group_name(n)
        if sub.get((p,n)) is not True:
            raise ValueError('请选择新建的附属项目')
        regroup(c,dict(op='createGroup',project=p,name=n))
    for p,n in sub:
        if not exists(c,p,n):raise ValueError('附属项目已变化，请刷新')
        if sub[p,n]:
            if main.get(p) is False:raise ValueError('附属项目必须归入对应的主项目')
            main[p]=True
        # A group stays visible at zero when its last paper is moved.
        c.execute("insert or ignore into group_names values(?,?)",(p,n))
    existing={}
    for i,p,n in c.execute("""select pid,project,name from chats240
        where pid in (select value from json_each(?))""",(L.enc(ids),)):
        existing.setdefault((i,p),set()).add(n)
    for i in ids:
        for p,yes in main.items():
            if yes:
                if not c.execute('select 1 from memberships where pid=? and name=?',(i,p)).fetchone():
                    L.link(c,i,p)
            else:detach(c,i,p,existing.get((i,p),()))
        for (p,n),yes in sub.items():
            if main.get(p) is False:continue
            if yes!=(n in existing.get((i,p),())):choose(c,i,p,n,yes)
    return len(ids)


def regroup(c,x):
    p=require(c,x['project'])
    n=group_name(x['name'])
    old=x.get('old')
    if old:
        old=group_name(old)
        if not exists(c,p,old):raise ValueError("附属项目已变化，请刷新")
    target=require(c,x.get('target',p))
    if x['op']!='removeGroup' and exists(c,target,n):
        raise ValueError("同一主项目下已有该名称，请选用其他名称")
    if old and x['op']=='renameGroup' and p==target:
        # Rename just the label. Existing aliases, exclusions and future imports follow it.
        c.execute("update chat_aliases set label=? where project=? and label=?",(n,p,old))
        c.execute("insert or ignore into chat_aliases values(?,?,?)",(p,old,n))
        c.execute("""insert or replace into group_choices
                     select pid,project,?,enabled from group_choices where project=? and name=?""",(n,p,old))
        c.execute("delete from group_choices where project=? and name=?",(p,old))
    elif old:
        for i, in c.execute("select pid from chats240 where project=? and name=?",(p,old)).fetchall():
            choose(c,i,p,old,False)
            if x['op']!='removeGroup':
                L.link(c,i,target)
                choose(c,i,target,n,True)
    if old:c.execute("delete from group_names where project=? and name=?",(p,old))
    if x['op']!='removeGroup':
        c.execute("insert into group_names values(?,?)",(target,n))
    return [target,n]


def action(x):
    op=x['op']
    if op=='renameMain':
        import phase
        phase.move(x['old'],x['name'])
        return L.project(x['name'])
    with L.db() as c:
        c.execute('begin' if op=='selection' else 'begin immediate')
        if op=='selection':return selection(c,x['ids'])
        if op=='assign':return assign(c,x)
        if op=='createMain':
            n=L.project(x['name'])
            if any(name.casefold()==n.casefold() for name, in c.execute('select name from projects')):
                raise ValueError("已有同名主项目")
            L.folder(n,c)
            c.execute("insert into projects values(?)",(n,))
            return n
        if op=='removeMain':
            import plugins250, json
            p=require(c,x['project'])
            if any(t.startswith(p+'/') for t, in c.execute('select name from projects')):
                raise ValueError('请先移走下级项目')
            if c.execute("""select 1 from memberships where name=?
                union all select 1 from group_names where project=?""",(p,p)).fetchone():
                raise ValueError('请先移走本项目的文献（含回收站）和附属项目')
            access=L.ROOT/'Database/mcp-access.json'
            if (access.is_file() and json.loads(access.read_text('utf8')).get('project')==p or
                    any(t['project']==p for t in plugins250.installed().values())):
                raise ValueError('此项目仍有授权，请先解除授权')
            path=undo.project_path(p)
            if path.exists():
                if any(path.iterdir()):raise ValueError('项目目录中仍有文件，已保留目录')
                path.rmdir()
                undo.fs(c,'rmdir',[p],path.mkdir)
            c.execute('delete from projects where name=?',(p,))
            return ''
        if op in ('createGroup','renameGroup','removeGroup'):
            if (op=='createGroup')!=('old' not in x) or op!='createGroup' and not x.get('old'):
                raise ValueError("请核对项目名称")
            return regroup(c,x)
    raise ValueError("未知操作")
