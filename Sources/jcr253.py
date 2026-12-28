"""Windows desktop only. Never invoked from an assistant or its hooks."""
import datetime,hashlib,json,os,re,threading,time,uuid
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit
import httpx
import library as L, annual240 as annual, ratings233 as R

guard=threading.Lock()
message=''
site='https://clarivate.com/news-sitemap.xml'
api='https://api.clarivate.com/apis/wos-journals/v1/journals'
preset='/18514221/0/0/ABUIABA-GAAgmdXo0QYogquGyAM.xlsx'
def local():
    key=hashlib.sha256(str(L.ROOT.resolve()).encode()).hexdigest()[:16]
    return Path(os.environ['LOCALAPPDATA'])/'LiteratureKing'/('jcr-'+key)

def config():
    return L.ROOT/'Database/jcr253.json'

def read(path):
    if not path.exists():return {}
    return json.loads(path.read_text('utf8'))

def write(path,raw):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    try:
        tmp.write_bytes(raw)
        tmp.replace(path)
    finally:tmp.unlink(missing_ok=True)

def options():
    data=read(config())
    return {k:data.get(k,True) is True for k in ('monthly','preset')}

def current():
    db=R.catalog()
    if db is None:return {}
    with closing(db):
        row=db.execute('select published,edition,year,source from editions order by published desc limit 1').fetchone()
        if not row:return {}
        return dict(day=row[0],edition=row[1],year=row[2],source=row[3])

def status():
    state=read(local()/'state.json')
    edition=current()
    with L.db() as c:
        matched,total=c.execute("""select count(case when json_extract(data,'$.status')='已匹配' then 1 end),count(*)
            from papers left join journal_snapshots on pid=id where trash=0""").fetchone()
    return dict(**options(),catalog=edition,checked=state.get('checked',''),latest=state.get('latest',''),
                result=message if guard.locked() else state.get('result',''),busy=guard.locked(),
                hasKey=(local()/'api.bin').is_file(),matched=matched,total=total)

def fetch(url,limit,**kw):
    data=bytearray()
    with httpx.stream('GET',url,timeout=20,follow_redirects=False,**kw) as response:
        response.raise_for_status()
        for part in response.iter_bytes():
            data.extend(part)
            if len(data)>limit:raise ValueError('下载文件过大，未安装')
    return bytes(data)

def release():
    from lxml import etree as E,html
    root=E.fromstring(fetch(site,4*1024**2),E.XMLParser(no_network=True,resolve_entities=False,load_dtd=False))
    today=datetime.date.today()
    candidates=[]
    for loc in root.iterfind('.//{*}loc'):
        url=loc.text or ''
        if not re.fullmatch(r'https://clarivate\.com/news/clarivate-[a-z0-9-]+/',url):continue
        if 'journal-citation-reports' not in url or not re.search('releases|unveils|announces',url):continue
        years=re.findall(r'\b20\d\d\b',url)
        if years and 2026<=int(years[0])<=today.year:candidates.append((int(years[0]),url))
    if not candidates:raise ValueError('官网未能确认新版日期，请稍后再查')
    year,url=max(candidates)
    page=html.fromstring(fetch(url,3*1024**2))
    title=' '.join(page.xpath('//h1//text()')).lower()
    stamp=' '.join(page.xpath('//*[contains(@class,"post-date")]/text()')).strip()
    if str(year) not in title or 'journal citation reports' not in title:raise ValueError('公告标题未通过核验')
    months='January February March April May June July August September October November December'.split()
    match=re.fullmatch(r'([A-Za-z]+) (\d{1,2}), (\d{4})',stamp)
    if not match or match[1] not in months or int(match[3])!=year:raise ValueError('公告日期未通过核验')
    day=datetime.date(year,months.index(match[1])+1,int(match[2]))
    if day>today:raise ValueError('请检查电脑日期')
    return day.isoformat()

def download_preset():
    for host in ('download.s21i.faiusr.com','download.s21i.co99.net'):
        try:raw=fetch('https://'+host+preset,10*1024**2,headers={'Referer':'https://www.sciencepub.cn/download/'})
        except httpx.HTTPError:continue
        if hashlib.sha256(raw).hexdigest()!=annual.PRESET_SHA:continue
        data=annual.parse(raw,True,2025)
        if len(data)==22643 and sum(len(pair[1]) for pair in data.values())==32215:return data
    raise ValueError('预设下载失败或指纹不符，可重试或自行导入')

def official(day,key):
    """Year-level requests only. Do not send a local journal list, queries or article metadata."""
    global message
    data={};digest=hashlib.sha256();year=int(day[:4])-1
    with httpx.Client(headers={'X-ApiKey':key},timeout=25,follow_redirects=False) as client:
        for quartile in ('Q1','Q2','Q3','Q4'):
            seen=set()
            for n in range(1,601):
                time.sleep(.26)
                message=f'正在下载官方 {year} 年指标 · {quartile} 第 {n} 页'
                r=client.get(api,params=dict(jcrYear=year,jif='gte:0.0',jifQuartile=quartile,limit=50,page=n))
                r.raise_for_status()
                digest.update(r.content)
                payload=r.json()
                meta=payload['metadata']
                hits=payload['hits']
                if int(meta['page'])!=n or not hits:raise ValueError('官方数据不完整，保留原表')
                for h in hits:
                    if h['id'] in seen or not any(int(v['year'])==year for v in h['journalCitationReports']):
                        raise ValueError('官方数据年份或分页异常，保留原表')
                    seen.add(h['id'])
                    impact=h['metrics']['impactMetrics']['jif']
                    ranks=h['ranks']['jif']
                    if not any(t.get('quartile')==quartile for t in ranks):raise ValueError('官方分区缺失，保留原表')
                    for t in ranks:
                        annual.add(data,h['name'],'',impact,t['category'],t.get('edition',''),t['quartile'],n)
                if len(seen)==int(meta['total']):break
            else:raise ValueError('官方分页数据未下载完整')
    if len(data)<19000:raise ValueError('官方分区表数量异常，保留原表')
    return data,digest.hexdigest()

def check(manual=False,only_preset=False):
    global message
    state=read(local()/'state.json')
    today=datetime.date.today().isoformat()
    opts=options()
    result=[]
    try:
        if (only_preset or (opts['preset'] and current().get('edition',0)<2026 and
             (manual or state.get('attempt')!=today))) and today>=annual.PRESET_DAY:
            message='正在下载并校验 2026 预设…'
            state['attempt']=today
            try:
                data=download_preset()
                if only_preset or options()['preset']:
                    with (L.undo250.desktop('annual240',{}) if manual else L.undo250.lock):
                        annual.install(annual.PRESET_DAY,annual.PRESET_NAME,annual.PRESET_SHA,data)
                    result.append('2026 预设已安装')
            except ValueError as err:result.append(str(err))
        if not only_preset and (manual or (opts['monthly'] and state.get('checked','')[:7]!=today[:7])):
            message='正在核对 Clarivate 官方公告…'
            state['checked']=L.now()
            day=release()
            state['latest']=day
            installed=current()
            year=int(day[:4])
            if installed.get('edition',0)>year:result.append('当前版本比已查到的公告更新')
            elif installed.get('edition')==year and installed['source']==annual.OFFICIAL:result.append('已安装最新官方年度表')
            elif (local()/'api.bin').is_file():
                import fulltext253
                key=fulltext253.unlock_bytes((local()/'api.bin').read_bytes()).decode()
                data,sha=official(day,key)
                with (L.undo250.desktop('annual240',{}) if manual else L.undo250.lock):
                    annual.install(day,annual.OFFICIAL,sha,data,True)
                result.append('已安装官方 '+str(year)+' 年度分区表')
            elif installed.get('edition')==year:result.append('本地与官方最新年份一致，未逐刊核对')
            else:result.append(f'官方已发布 {year} 版，请导入年度表或配置授权密钥')
    except httpx.HTTPStatusError as e:
        result.append('官方服务返回 '+str(e.response.status_code)+'，请核对授权或稍后重试')
    except httpx.HTTPError:result.append('官网暂时无法连接，保留原表')
    except Exception as e:result.append(str(e) if type(e) is ValueError and str(e).startswith(('官方','官网','公告','请检查','本年')) else '未完成更新，请检查授权和数据格式')
    finally:
        if result:state['result']='。'.join(result)
        write(local()/'state.json',L.enc(state).encode())

def start(manual=False,only_preset=False):
    if not guard.acquire(False):return
    def work():
        try:check(manual,only_preset)
        finally:guard.release()
    threading.Thread(target=work,daemon=True).start()

def background():
    def loop():
        while True:
            try:
                state=read(local()/'state.json');today=datetime.date.today().isoformat()
                opts=options()
                if (opts['monthly'] and state.get('checked','')[:7]!=today[:7]) or (
                    opts['preset'] and current().get('edition',0)<2026 and state.get('attempt')!=today):
                    start()
            except Exception:pass
            time.sleep(3600)
    threading.Thread(target=loop,daemon=True).start()

def action(x):
    op=x.get('op','status')
    if op=='save':
        import fulltext253
        key=x.get('key','').strip()
        if key and not re.fullmatch(r'[\x21-\x7e]{8,256}',key):raise ValueError('请检查 API 密钥格式')
        if guard.locked():raise ValueError('更新正在进行，请稍后再保存')
        if key:write(local()/'api.bin',fulltext253.lock_bytes(key.encode()))
        elif x.get('clear') is True:(local()/'api.bin').unlink(missing_ok=True)
        write(config(),L.enc({k:x[k] is True for k in ('monthly','preset')}).encode())
    elif op in ('check','preset'):start(True,op=='preset')
    elif op=='refill':annual.refill()
    elif op!='status':raise ValueError('未知期刊操作')
    return status()
