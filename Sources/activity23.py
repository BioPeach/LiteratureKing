import library as L,datetime as dt,calendar
def setup(c):
 c.execute('create table if not exists activity23(day text,k integer,obj text,primary key(day,k,obj))')
 if not c.execute("select 1 from sqlite_master where type='trigger' and name='track23_papers'").fetchone():
  c.execute("insert or ignore into activity23 select coalesce(date(created),''),0,id from papers")
  c.execute("insert or ignore into activity23 select '',1,id from papers where file!=''")
  c.execute("insert or ignore into activity23 select '',2,id from attachments")
  c.execute("insert or ignore into activity23 select coalesce(date(at),''),3,eid from search_events where purpose!='手动收录'")
  c.execute("insert or ignore into activity23 select '',4,id from papers where note!=''")
  c.execute("insert or ignore into activity23 select '',5,id from marks")
  c.execute("insert or ignore into activity23 select '',6,id from slides")
  for k,table,action,cond,obj in [
   (0,'papers','insert','1','new.id'),(1,'papers','update of file',"new.file!='' and old.file=''","new.id"),
   (2,'attachments','insert','1','new.pid||new.sha'),(3,'search_events','insert',"new.purpose!='手动收录'",'new.eid'),
   (4,'papers','update of note',"new.note!=old.note and trim(new.note)!=''",'new.id'),
   (4,'note_styles','insert',"new.body!=''",'new.pid'),
   (5,'marks','insert','1','hex(randomblob(16))'),(6,'slides','insert','1','new.id')]:
   suffix=table+('_'+str(k) if table=='papers' and k else '')
   c.execute(f"""create trigger track23_{suffix} after {action} on {table} when {cond}
    begin insert into activity23 values(date('now','localtime'),{k},{obj}) on conflict do nothing;end""")
def stats(x):
 date=dt.date.fromisoformat(x['date']) if x.get('date') else dt.date.today()
 mode=x.get('mode','月')
 if mode=='周':
  start=date-dt.timedelta(days=date.weekday());end=start+dt.timedelta(days=7)
 elif mode=='年':
  start=date.replace(month=1,day=1);end=start.replace(year=start.year+1)
 else:
  start=date.replace(day=1);end=start+dt.timedelta(days=calendar.monthrange(start.year,start.month)[1])
 # Each surviving paper is a single record. The merge routine keeps its earliest creation date.
 with L.db() as c:
  days=dict(c.execute('''select date(created),count(*) from papers
    where trash=0 and created>=? and created<? and date(created) is not null
    group by date(created)''',(str(start),str(end))))
 return dict(days=days,total=sum(days.values()),start=str(start),end=str(end),prev=str(start-dt.timedelta(days=1)),weekday=start.weekday(),length=(end-start).days)
