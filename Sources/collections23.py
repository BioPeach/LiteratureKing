import library as L
import re
def setup(c):
 c.execute('create table if not exists favfolders(id integer primary key autoincrement, parent integer references favfolders(id) on delete cascade,name text not null)')
 c.execute("create unique index if not exists favname on favfolders(ifnull(parent,0),name collate nocase)")
 c.execute('create table if not exists favlinks(fid integer references favfolders(id) on delete cascade,pid integer references papers(id) on delete cascade,primary key(fid,pid))')
 c.execute('create index if not exists favpaper on favlinks(pid)')
def action(x):
 with L.db() as c:
  op=x.get('op','list');f=x.get('fid');i=x.get('id')
  if op=='list':
   return [dict(r) for r in c.execute('select f.*,count(p.id) n from favfolders f left join favlinks l on l.fid=f.id left join papers p on p.id=l.pid and p.trash=0 group by f.id order by f.name collate nocase')]
  if op=='get':return [r[0] for r in c.execute('select fid from favlinks where pid=?',(i,))]
  c.execute('begin immediate')
  if op=='collect':
   import projects250
   ids=projects250.checked(c,x['ids'])
   add=set(x.get('add',[]));remove=set(x.get('remove',[]))
   if add & remove or (remove and len(ids)>1):
    raise ValueError('批量收藏只能加入，不能移出')
   for fid in add|remove:
    if type(fid)!=int or not c.execute('select 1 from favfolders where id=?',(fid,)).fetchone():
     raise ValueError('收藏夹已变化，请重新选择')
   name=x.get('name','').strip()
   if name:
    if len(name)>120 or re.search(r'[/\x00-\x1f]',name):raise ValueError('请输入不含斜杠的名称，最多 120 字')
    try:add.add(c.execute('insert into favfolders(name) values(?)',(name,)).lastrowid)
    except L.sqlite3.IntegrityError:raise ValueError('已有同名收藏夹，请直接勾选')
   for fid in add:
    c.executemany('insert or ignore into favlinks values(?,?)',((fid,pid) for pid in ids))
   for fid in remove:c.execute('delete from favlinks where fid=? and pid=?',(fid,ids[0]))
   return len(ids)
  if op in ('create','rename'):
   name=x['name'].strip()
   if not name or len(name)>120 or re.search(r'[/\x00-\x1f]',name):raise ValueError('名称不能为空、超过 120 字或包含斜杠')
   try:
    if op=='create':return c.execute('insert into favfolders(parent,name) values(?,?)',(f,name)).lastrowid
    c.execute('update favfolders set name=? where id=?',(name,f))
   except L.sqlite3.IntegrityError:raise ValueError('同级收藏夹名称重复或上级已删除')
  elif op=='delete':c.execute('delete from favfolders where id=?',(f,))
  elif op in ('add','remove'):
   for pid in x['ids']:
    if not c.execute('select 1 from papers where id=? and trash=0',(pid,)).fetchone():raise ValueError('文献已移除')
    if op=='add':c.execute('insert or ignore into favlinks values(?,?)',(f,pid))
    else:c.execute('delete from favlinks where fid=? and pid=?',(f,pid))
  elif op=='set':
   if not c.execute('select 1 from papers where id=? and trash=0',(i,)).fetchone():raise ValueError('文献已移除')
   for n in x['remove']:c.execute('delete from favlinks where fid=? and pid=?',(n,i))
   for n in x['add']:c.execute('insert or ignore into favlinks values(?,?)',(n,i))
  else:raise ValueError('未知操作')
