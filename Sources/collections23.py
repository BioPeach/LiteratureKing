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
