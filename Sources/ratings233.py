"""JCR snapshots for local papers. Journal catalogue and paper data are separate."""
from pathlib import Path
import re,datetime,sqlite3,json,unicodedata
from contextlib import closing

def title_key(s):
    s=unicodedata.normalize('NFKC',s or '').casefold().strip()
    return re.sub(r'[\W_]+','',s.replace('&','and'))

def serials(text):
    return {n.replace('-','') for n in re.findall(r'(?<![0-9])\d{4}-?\d{3}[\dX](?![0-9A-Z])',str(text).upper())}

def catalog():
    import library
    p=library.ROOT/'Database'/'journal-editions.sqlite3'
    return sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=1) if p.is_file() else None

def setup(c):
    fresh=not c.execute("select 1 from sqlite_master where name='journal_snapshots'").fetchone()
    c.execute('create table if not exists journal_snapshots(pid integer primary key references papers(id) on delete cascade, data text not null)')
    c.execute('create table if not exists journal_pending(pid integer primary key references papers(id) on delete cascade, historical integer)')
    # Older running import workers also enqueue new and corrected metadata.
    c.execute("""create trigger if not exists queue_journal_insert after insert on papers
      begin insert into journal_pending values(new.id,0) on conflict do nothing;end""")
    c.execute("""create trigger if not exists queue_journal_change after update of journal,extra on papers
      when new.journal is not old.journal or json_extract(new.extra,'$.ISSN','$.eISSN','$.issn','$.eissn') is not json_extract(old.extra,'$.ISSN','$.eISSN','$.issn','$.eissn')
      begin insert into journal_pending values(new.id,0) on conflict do nothing;end""")
    if fresh:c.execute('insert or ignore into journal_pending select id,1 from papers')
    else:
        c.execute("""insert or ignore into journal_pending select p.id,1 from papers p left join journal_snapshots s on p.id=s.pid
            where s.pid is null or json_extract(s.data,'$.status') in ('入库日期无对应版本','缺少本地期刊表','尚未安装期刊表，请在设置中检查或导入','本版未匹配')""")
    flush(c)

def identify(db,r):
    pid,journal,extra,created,historical=r
    result=dict(recorded=datetime.date.today().isoformat(),historical=bool(historical),created=(created or '')[:10],input=journal)
    if not db:return dict(result,status='缺少本地期刊表')
    release=db.execute("select published,edition,year,source from editions where published<=? order by published desc limit 1",(result['created'],)).fetchone()
    if not release:
        release=db.execute('select published,edition,year,source from editions order by published limit 1').fetchone()
        if not release:return dict(result,status='尚未安装期刊表，请在设置中检查或导入')
        result.update(historical=True,later=True)
    published,edition,year,source=release
    result.update(published=published,edition=edition,year=year,source=source)
    k=title_key(journal)
    if k in ('biorxiv','medrxiv','arxiv','researchsquare','chemrxiv','ssrn'):return dict(result,status='预印本')
    x=json.loads(extra or '{}')
    issns=serials([v for f,v in x.items() if f.lower() in ('issn','eissn','printissn','electronicissn')])
    def lookup(keys):
        return {n for token in keys for n, in db.execute('select jid from lookup where published=? and token=?',(published,token))}
    by_id=lookup(['i'+n for n in issns])
    by_title=lookup(['n'+k]) if k else set()
    if not by_title and journal:
        base=re.split(r'\s+:\s+|\s+\([^()]+\)\s*$',journal,1)[0]
        if base!=journal and len(title_key(base))>=5:by_title=lookup(['n'+title_key(base)])
    if by_id and by_title and not by_id.intersection(by_title):
        return dict(result,status='刊名与 ISSN 冲突')
    found=by_id.intersection(by_title) if by_id and by_title else by_id or by_title
    if not found:return dict(result,status='本版未匹配' if k or issns else '缺少期刊信息')
    if len(found)!=1:return dict(result,status='期刊匹配不唯一')
    title,serial,impact,subjects=db.execute('select title,serial,impact,subjects from journals where jid=?',(next(iter(found)),)).fetchone()
    if issns and serials(serial) and not issns.intersection(serials(serial)):
        return dict(result,status='刊名与 ISSN 冲突')
    subjects=json.loads(subjects)
    qs=sorted({q for name,index,q in subjects if q in ('Q1','Q2','Q3','Q4')})
    return dict(result,status='已匹配',journal=title,serial=serial,match='ISSN' if by_id else '刊名',impact=impact if impact!='N/A' else None,quartile=qs[0] if qs else None,subjects=subjects)

def flush(c,pid=None):
    sql='select p.id,p.journal,p.extra,p.created,w.historical from journal_pending w join papers p on p.id=w.pid'
    rows=c.execute(sql+(' where w.pid=?' if pid else ''),(pid,) if pid else ()).fetchall()
    if not rows:return
    db=catalog()
    if db is None:return
    with closing(db):
        for r in rows:
            res=identify(db,r)
            old=c.execute('select data from journal_snapshots where pid=?',(r[0],)).fetchone()
            if old:
                before=json.loads(old[0])
                if (before.get('impact') or before.get('quartile')) and before.get('journal')==res.get('journal'):
                    res=before
                elif all(res.get(k)==before.get(k) for k in ('input','journal','status','impact','quartile','published')):res=before
                else:res['historical']=True
            c.execute("insert or replace into journal_snapshots(pid,data) values(?,?)",(r[0],json.dumps(res,ensure_ascii=False)))
            c.execute("delete from journal_pending where pid=?",(r[0],))

def add_to_rows(c,rows):
    if not rows:return
    ids=[r['id'] for r in rows]
    data={pid:json.loads(s) for pid,s in c.execute("select pid,data from journal_snapshots where pid in ("+','.join('?'*len(ids))+")",ids)}
    for r in rows:r['rating']=data.get(r['id'])
