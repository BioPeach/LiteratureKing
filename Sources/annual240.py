import json,sqlite3,datetime,hashlib,re,uuid,csv,io
from contextlib import closing
import library as L,ratings233 as R
def apply(x):
 day=datetime.date.fromisoformat(x['published'])
 if day>datetime.date.today() or day.year<1997:raise ValueError('请填写真实发布日期')
 text=x['csv'].lstrip('\ufeff')
 reader=csv.DictReader(io.StringIO(text))
 if reader.fieldnames!=['title','issn','eissn','impact','category','index','quartile']:raise ValueError('请使用模板列名与顺序')
 data={}
 for r in reader:
  t=r['title'].strip();s=' / '.join(filter(None,[r['issn'],r['eissn']]))
  if not t or not R.serials(s) or not re.fullmatch(r'(?:\d{1,4}(?:\.\d{1,4})?|N/A|<0.1)',r['impact']) or r['quartile'] not in ['Q1','Q2','Q3','Q4','N/A']:raise ValueError('第 '+str(reader.line_num)+' 行字段无效')
  group=data.setdefault((t,s),(r['impact'],[]))
  if group[0]!=r['impact']:raise ValueError('同一期刊影响因子冲突')
  group[1].append([r['category'],r['index'],r['quartile']])
 if len(data)<1 or not x['source'].strip():raise ValueError('缺少期刊或来源')
 db=L.ROOT/'Database/journal-editions.sqlite3'
 if not db.exists():raise ValueError('未安装期刊目录')
 with closing(sqlite3.connect(db)) as c,c:
  with closing(sqlite3.connect(L.ROOT/'Backups'/('catalog-'+uuid.uuid4().hex+'.sqlite3'))) as out:c.backup(out)
  c.execute('begin immediate')
  if str(day)<=c.execute('select ifnull(max(published),"") from editions').fetchone()[0]:raise ValueError('仅可导入新的年度版本')
  c.execute('insert into editions values(?,?,?,?,?)',(str(day),day.year,day.year-1,x['source'],hashlib.sha256(text.encode()).hexdigest()))
  for (title,serial),(impact,subjects) in data.items():
   j=c.execute('insert into journals(title,serial,impact,subjects) values(?,?,?,?)',(title,serial,impact,L.enc(subjects))).lastrowid
   keys={'n'+R.title_key(title)}|{'i'+n for n in R.serials(serial)}
   c.executemany('insert into lookup values(?,?,?)',[(str(day),k,j) for k in keys])
 with L.db() as c:
  c.execute("insert or ignore into journal_pending select id,1 from papers where id not in(select pid from journal_snapshots where json_extract(data,'$.journal') is not null)")
  R.flush(c)
 return len(data)
