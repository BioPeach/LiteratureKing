"""Annual JCR tables. Read cells only, never follow workbook links or run formulas."""
import base64,csv,datetime,hashlib,io,json,re,sqlite3,uuid,zipfile
from contextlib import closing
import library as L, ratings233 as R

PRESET_DAY='2026-06-17'
PRESET_SHA='0e3cf0bc90e4db1a82d9dc60a53f86e0d827a66580832e54c0f31e7ec5703565'
PRESET_NAME='SciencePub 学术整理版 · JCR 2026'
OFFICIAL='Clarivate · Web of Science Journals API'
def path():
    return L.ROOT/'Database/journal-editions.sqlite3'

def ensure():
    with closing(sqlite3.connect(path(),timeout=20)) as c,c:
        c.executescript("""create table if not exists editions(published text primary key,edition integer,year integer,source text,sha text);
        create table if not exists journals(jid integer primary key,title text,serial text,impact text,subjects text);
        create table if not exists lookup(published text,token text,jid integer);
        create index if not exists idx_lookup on lookup(published,token);""")

def workbook(raw):
    from lxml import etree as E
    def rows(z,name,tag):
        with z.open(name) as stream:
            for _,node in E.iterparse(stream,events=('end',),tag='{*}'+tag,no_network=True,load_dtd=False,resolve_entities=False):
                yield node
                node.clear()
                while node.getprevious() is not None:del node.getparent()[0]
    def string(node):
        return ''.join(t.text or '' for t in node.iterfind('.//{*}t'))
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(f.file_size for f in z.infolist())>125*1024**2 or len(z.infolist())>2000:raise ValueError('Excel 文件解压后过大')
        strings=[string(x) for x in rows(z,'xl/sharedStrings.xml','si')] if 'xl/sharedStrings.xml' in z.namelist() else []
        for row in rows(z,'xl/worksheets/sheet1.xml','row'):
            cells=['']*100
            for cell in row.iterfind('{*}c'):
                n=0
                for ch in re.match('[A-Z]*',cell.get('r',''))[0]:n=n*26+ord(ch)-64
                if not 1<=n<=100:continue
                t=cell.get('t')
                v=cell.findtext('{*}v') or ''
                cells[n-1]=strings[int(v)] if t=='s' else string(cell) if t=='inlineStr' else v
            yield cells

def table(raw,xlsx):
    if xlsx:yield from workbook(raw);return
    try:s=raw.decode('utf-8-sig')
    except UnicodeDecodeError:s=raw.decode('gb18030')
    yield from csv.reader(io.StringIO(s),delimiter='\t' if '\t' in s[:1024] else ',')

def parse(raw,xlsx,year):
    labels=[('title','journalname','journaltitle','fulljournaltitle','期刊名','期刊名称','刊名'),
            ('issn','issn号','printissn'),('eissn','eissn号','electronicissn'),
            ('impact','if','jif','journalimpactfactor','影响因子','期刊影响因子'),
            ('category','categories','woscategory','wos学科信息','学科','学科分类'),
            ('index','edition','editions','引用索引版本','索引'),
            ('quartile','jifquartile','jcrquartile','分区','jcr分区','jif分区')]
    data={};cols=None
    for i,line in enumerate(table(raw,xlsx),1):
        if i>120000:raise ValueError('期刊表行数过多')
        if cols is None:
            if i>20:break
            keys=[re.sub(r'[\W_]+','',s.lower()) for s in line]
            found=[next((n for n,k in enumerate(keys) if re.sub('^20[0-9]{2}年?','',k) in names),None) for names in labels]
            if any(found[n] is None for n in (0,3,6)) or found[1:3]==[None,None]:continue
            for n in (3,6):
                if keys[found[n]].startswith('20') and not keys[found[n]].startswith(str(year)):raise ValueError('表头指标年与发布日期不一致')
            cols=found
            continue
        if not any(s.strip() for s in line):continue
        title,a,b,impact,subject,idx,q=[line[k].strip() if k is not None and k<len(line) else '' for k in cols]
        if not title or title.lower().startswith(('copyright ©','copyright notice','© ')):continue
        serial=' / '.join(dict.fromkeys(v.upper() for v in (a,b) if R.serials(v)))
        if not serial:raise ValueError('第 '+str(i)+' 行没有有效 ISSN')
        add(data,title,serial,impact,subject,idx,q,i)
    if not cols:raise ValueError('未找到表头。请提供刊名、ISSN 或 eISSN、影响因子和 JIF 分区')
    if not data:raise ValueError('文件没有期刊数据')
    return data

def add(data,title,serial,impact,subject,idx,q,i):
    impact=str(impact or '').replace(' ','')
    q=(q or '').strip().upper()
    if impact in ('','-','—','N/A','N/A*','NotAvailable'):impact='N/A'
    if q in ('','—','-','N/A','N/A*'):q='N/A'
    if not title or not re.fullmatch(r'(?:\d{1,4}(?:\.\d{1,4})?|N/A|<0.1)',impact) or q not in ('Q1','Q2','Q3','Q4','N/A'):
        raise ValueError('第 '+str(i)+' 行影响因子或分区无效')
    pair=data.setdefault((title,serial),(impact,[]))
    if pair[0]!=impact:raise ValueError('同一期刊有多个影响因子')
    sub=[subject,idx,q]
    if sub not in pair[1]:pair[1].append(sub)

def install(day,source,sha,data,replace=False):
    date=datetime.date.fromisoformat(day)
    if date>datetime.date.today() or date.year<1997 or date.isoformat()!=day:raise ValueError('请填写实际发布日期')
    if not data or not source.strip():raise ValueError('缺少期刊或来源')
    ensure()
    with closing(sqlite3.connect(path(),timeout=20)) as c,c:
        old=c.execute('select published,source from editions where edition=?',(date.year,)).fetchone()
        if old and (not replace or old[1]==OFFICIAL):raise ValueError('本年度已安装，请核对是否需要替换目录。官方在线版本受保护')
        with closing(sqlite3.connect(L.ROOT/'Backups'/('catalog-'+uuid.uuid4().hex+'.sqlite3'))) as b:c.backup(b)
        c.execute('begin immediate')
        if old:
            c.execute('delete from journals where jid in (select jid from lookup where published=?)',(old[0],))
            c.execute('delete from lookup where published=?',(old[0],))
            c.execute('delete from editions where published=?',(old[0],))
        c.execute('insert into editions values(?,?,?,?,?)',(day,date.year,date.year-1,source,sha))
        for (title,serial),(impact,subjects) in data.items():
            j=c.execute('insert into journals(title,serial,impact,subjects) values(?,?,?,?)',(title,serial,impact,L.enc(subjects))).lastrowid
            keys={'n'+R.title_key(title)}|{'i'+n for n in R.serials(serial)}
            c.executemany('insert into lookup values(?,?,?)',[(day,k,j) for k in keys])
    refill()
    return len(data)

def refill():
    with L.db() as c:
        c.execute("""insert or ignore into journal_pending select p.id,1 from papers p left join journal_snapshots j on p.id=j.pid
            where p.trash=0 and json_extract(j.data,'$.impact') is null and json_extract(j.data,'$.quartile') is null""")
        R.flush(c)

def apply(x):
    raw=base64.b64decode(x['xlsx'],validate=True) if x.get('xlsx') else base64.b64decode(x['encoded'],validate=True) if x.get('encoded') else x['csv'].encode()
    if len(raw)>20*1024**2:raise ValueError('年度表最大 20 MiB')
    day=x['published']
    try:data=parse(raw,bool(x.get('xlsx')),datetime.date.fromisoformat(day).year-1)
    except (IndexError,KeyError,zipfile.BadZipFile,UnicodeError):raise ValueError('请检查文件是否为标准 CSV 或 XLSX')
    source=x['source'].strip()
    if not source:raise ValueError('请注明期刊表来源')
    return install(day,'本地导入 · '+source[:100],hashlib.sha256(raw).hexdigest(),data,x.get('replace') is True)
