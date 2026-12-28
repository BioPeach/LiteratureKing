"""Full-text acquisition. Never forward local paths, institution data or browser state."""
import base64, contextvars, hashlib, html, io, json, os, re, time, uuid, webbrowser
from urllib.parse import urlsplit, quote
from pathlib import Path
import library as L
from phase import key

LIMIT=100*1024**2
FIELD='_full253'
LABELS={'published':'正式出版 PDF','pdf':'原版 PDF · 版本未确认','accepted':'作者接受稿',
        'xml':'XML 正文重排版','html':'网页正文重排版','preprint':'预印本','draft':'预印本重排版'}
RANK=dict(published=50,pdf=40,accepted=30,xml=25,html=24,preprint=20,draft=10)
PUBLISHERS=set('www.nature.com www.science.org academic.oup.com www.cell.com www.sciencedirect.com www.annualreviews.org onlinelibrary.wiley.com link.springer.com journals.plos.org www.mdpi.com www.frontiersin.org bioinformatics.oxfordjournals.org elifesciences.org journals.asm.org bmcbioinformatics.biomedcentral.com genomebiology.biomedcentral.com www.bmj.com journals.sagepub.com jamanetwork.com'.split())
HOSTS=PUBLISHERS|set('hal.science zenodo.org repository.cam.ac.uk eprints.whiterose.ac.uk www.researchsquare.com openreview.net www.jstage.jst.go.jp'.split())
TURN=contextvars.ContextVar('fulltext253',default=None)
MISMATCH='题名、标识或文献类型不符，未关联'
EMPTY='未找到可核验的开放全文，可能需要机构访问'
def lock_bytes(data):
    import win32crypt
    return win32crypt.CryptProtectData(data,'LiteratureKing',None,None,None,1)
def unlock_bytes(data):
    import win32crypt
    return win32crypt.CryptUnprotectData(data,None,None,None,1)[1]
def prefs_file():
    return Path(os.environ['LOCALAPPDATA'])/'LiteratureKing'/'access253.bin'
def prefs():
    p=prefs_file()
    if not p.is_file():return dict(discover=True)
    try:return json.loads(unlock_bytes(p.read_bytes()))
    except Exception:return dict(discover=False,unreadable=True)
def portal(url):
    q=urlsplit(url)
    if q.scheme!='https' or not q.hostname or q.username is not None or q.password is not None or re.search(r'[\s\\\x00-\x1f]',url) or q.fragment or len(url)>512:
        raise ValueError('请输入学校或图书馆的 HTTPS 登录地址，不要粘贴登录后的链接')
    if q.query and not re.fullmatch(r'(?:url|target|dest)=\{url\}',q.query,re.I):
        raise ValueError('请使用不含登录参数的入口，或使用 ?url={url} 代理模板')
    return url
def set_prefs(x):
    p=prefs_file()
    if x.get('reset'):
        p.unlink(missing_ok=True)
        return prefs()
    v={k:str(x.get(k,'')).strip()[:120] for k in ('institution','account')}
    v.update(url=portal(x['url'].strip()) if x.get('url','').strip() else '',discover=bool(x.get('discover')))
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix('.'+uuid.uuid4().hex)
    tmp.write_bytes(lock_bytes(L.enc(v).encode()))
    tmp.replace(p)
    return v

def workspace(path):
    if not path or str(path).startswith(('//','\\')):return
    p=Path(path)
    if not p.is_absolute() or len(p.parts)<3 or p==Path.home() or not p.is_dir():return
    import ctypes
    if ctypes.windll.kernel32.GetDriveTypeW(str(p.anchor))!=3:return
    if p.resolve()!=p or p.is_relative_to(L.ROOT) or p.is_relative_to(Path.home()/'.codex'):return
    return p

def capture(x,cfg):
    try:
        if cfg.get('mode')=='off' or not (L.ROOT/'Database/full-access.enabled').exists() or (L.ROOT/'Database/mcp-access.json').exists():return
        path=workspace(x.get('cwd'))
        if path and prefs()['discover']:
            return base64.b64encode(lock_bytes(L.enc([str(path),time.time()]).encode())).decode()
    except Exception:pass

def recent(batch):
    if not batch:return
    try:
        import archive250 as ar
        s=ar.state(batch)
        if not s.get('work253') or s.get('blocked') or s.get('history') or not prefs().get('discover'):return
        if any((L.ROOT/'Database'/n).exists() for n in ('mcp-access.json','codex.disabled')) or not (L.ROOT/'Database/full-access.enabled').exists():return
        path,start=json.loads(unlock_bytes(base64.b64decode(s['work253'])))
        root=workspace(path)
        if not root or time.time()-start>86400:return
        files=[]; todo=[root]; left=3000
        while todo and left>0:
            d=todo.pop()
            try:
                for p in d.iterdir():
                    left-=1
                    if left<0:break
                    if p.name.startswith('.') or p.name in ('node_modules','__pycache__','venv','_runtime','Backups','Library','Database','Projects'):continue
                    st=p.lstat()
                    if st.st_file_attributes & 0x400:continue
                    if p.is_dir():
                        if len(p.parts)-len(root.parts)<4 and (p.name.lower() in ('tmp','temp','downloads','papers','pdf','文献','下载') or st.st_mtime>=start-1):todo.append(p)
                    elif p.suffix.lower() in ('.pdf','.xml','.html','.htm') and start-1<=st.st_mtime<=time.time()+2 and 0<st.st_size<=LIMIT:
                        files.append((st.st_mtime,p))
            except OSError:continue
        for _,p in sorted(files,reverse=True)[:32]:yield p
    except Exception:return

def text(node):
    return ' '.join(''.join(node.itertext()).split())

def pmc_id(m):
    v=str(m.get('pmcid') or m.get('PMCID') or '').strip().upper()
    return v if re.fullmatch(r'PMC[1-9][0-9]{0,11}',v) else ''

def pmc_copy(raw,m):
    """A single, user-supplied PMC article copied as plain text. No URLs are fetched."""
    if len(raw)>4*1024**2:raise ValueError('复制的正文超过 4 MiB')
    lines=[' '.join(t.split()) for t in raw.decode('utf-8-sig').splitlines() if t.strip()]
    entries=[(i,x) for i,t in enumerate(lines) if (x:=re.match(r'^PMCID:\s*(PMC\d+)\b',t,re.I))]
    if len(entries)!=1 or not pmc_id(m) or entries[0][1][1].upper()!=pmc_id(m):
        raise ValueError('请复制一篇完整的 PMC 文章，核对 PMCID 与题录是否一致')
    pos,ident=entries[0]
    pmid=re.search(r'\bPMID:\s*(\d+)',lines[pos])
    if pmid and m.get('pmid') and pmid[1]!=str(m['pmid']):raise ValueError(MISMATCH)
    header='\n'.join(lines[:pos])
    dois=list(re.finditer(r'\bdoi:\s*(10\.\d{4,9}/\S+)',header,re.I))
    if not dois or not m.get('title'):raise ValueError('请包含文首期刊、DOI 和完整题名')
    doi=L.norm(dois[-1][1])
    title=m['title']
    if (m.get('doi') and doi!=L.norm(m['doi'])) or key(header[dois[-1].end():].strip().split('\n')[0])!=key(title):
        raise ValueError(MISMATCH)
    body=lines[pos+1:]
    error='正文不完整，请包含正文和参考文献，只有摘要时请下载原版 PDF'
    if 'References' not in body:raise ValueError(error)
    end=body.index('References')
    main=body[:end]
    if 'Associated Data' in body[end:]:body=body[:body.index('Associated Data',end)]
    body=[t for t in body if t!='Open in a new tab' and not t.startswith('Articles from ')]
    if not any(len(t)>36 for t in body[body.index('References')+1:]):raise ValueError(error)
    sections=[j for j,t in enumerate(main) if re.fullmatch(r'(?:\d+\.?\s+)?(?:Introduction|Background|Results(?: and Discussion)?|Discussion|(?:Materials? and )?Methods|Patients and Methods|Case report|Conclusions?)',t,re.I)]
    if sections:
        narrative=main[sections[0]+1:]
    elif 'Abstract' not in main and 'Author contributions' in main and any(t.startswith(('Fig. 1','Figure 1')) for t in main):
        narrative=main[:main.index('Author contributions')]
    else:raise ValueError(error)
    paragraphs=[t for t in narrative if len(t)>100]
    if len(paragraphs)<3 or sum(map(len,paragraphs))<1500:raise ValueError(error)
    headings={'Abstract','References','Acknowledgments','Funding','Author contributions','Footnotes','Data availability','Competing interests','Ethics approval'}|{main[j] for j in sections}
    from lxml import etree as E
    article=E.Element('article')
    meta=E.SubElement(E.SubElement(article,'front'),'article-meta')
    E.SubElement(meta,'article-id',{'pub-id-type':'doi'}).text=doi
    E.SubElement(E.SubElement(meta,'title-group'),'article-title').text=title
    content=E.SubElement(article,'body')
    for line in body:
        E.SubElement(content,'title' if line in headings else 'p').text=line
    return E.tostring(article,encoding='utf-8')

def confirmed_legacy(m,first):
    """Only for an explicitly confirmed local PMC original without a printed DOI."""
    year=str(m.get('year',''))
    author=re.match(r'[A-Za-z-]{4,}',m.get('authors') or '')
    if not pmc_id(m) or not author or not re.fullmatch(r'(?:19\d\d|200[0-4])',year):return False
    if not re.search(r'\b'+year+r'\b',first[:500]) or not re.search(r'\b'+author[0]+r'\b',first[:1200],re.I):return False
    title=m.get('title','')
    # Some historic scans transcribe Greek alpha as a Latin a.
    normalized=key(re.sub(r'\balpha\b','α',title,flags=re.I))
    return len(normalized)>=40 and (normalized in key(first[:900]) or
        ('α' in normalized and normalized.replace('α','a') in key(first[:900])) or key(title) in key(first[:900]))

def reflow(raw,kind,m,source):
    """Extract only inert text. Do not pass source markup to the PDF renderer."""
    from lxml import etree as E
    import pymupdf as fitz
    if len(raw)>16*1024**2:raise ValueError('网页或 XML 超过 16 MiB')
    if kind=='xml':
        tree=E.fromstring(raw,E.XMLParser(no_network=True,load_dtd=False,resolve_entities=False,huge_tree=False))
        for t in tree.iter():
            if isinstance(t.tag,str):t.tag=E.QName(t).localname
        art=next(tree.iter('article'),None)
        if art is None or art.find('body') is None:raise ValueError('来源未提供可归档的 XML 正文')
        front=art.find('front/article-meta')
        if front is None:raise ValueError(MISMATCH)
        node=front.find('title-group/article-title')
        title=text(node) if node is not None else ''
        doi=front.findtext('article-id[@pub-id-type="doi"]','')
        sections=[front,art.find('body'),art.find('back')]
        body=sections[1]
        draft=art.get('article-type')=='preprint'
        if front.find('.//abstract') is not None:sections[0]=front.find('.//abstract')
        else:sections[0]=None
        notice=' '.join(text(n) for n in front.findall('permissions'))
        authors=', '.join(' '.join(n.itertext()) for n in front.findall('.//contrib/name'))
    else:
        tree=E.fromstring(raw,E.HTMLParser(no_network=True,encoding='utf-8' if b'charset=' not in raw[:4000].lower() else None))
        for n in tree.xpath('//script|//style|//nav|//aside|//form|//footer|//noscript|//iframe|//*[@hidden]'):
            if n.getparent() is not None:n.getparent().remove(n)
        info={n.get('name','').lower():n.get('content','') for n in tree.iter('meta')}
        title=info.get('citation_title') or info.get('dc.title') or next((text(n) for n in tree.iter('h1')),'')
        doi=info.get('citation_doi') or info.get('dc.identifier','')
        authors=', '.join(tree.xpath('//meta[@name="citation_author"]/@content'))
        notice=info.get('dc.rights','')
        matches=tree.xpath('//*[@itemprop="articleBody"]|//*[@id="article-body"]|//article|//main')
        if not matches:raise ValueError('未识别到独立的网页正文')
        body=max(matches,key=lambda n:len(text(n)))
        for abstract in body.xpath('.//*[contains(translate(@class,"ABSTRACT","abstract"),"abstract") or starts-with(@id,"abstract")]'):
            if abstract.getparent() is not None and abstract.tag in ('section','div','aside'):abstract.getparent().remove(abstract)
        sections=[body];draft=False
        heads=' '.join(text(h) for h in body.xpath('.//h2|.//h3|.//h4'))
        if not re.search(r'method|result|discussion|conclusion|findings|background|引言|结果|讨论|结论|方法',heads,re.I) or re.search(r'purchase access|subscribe to (?:read|access)|access through your institution to read|登录后查看全文',text(body),re.I):
            raise ValueError('网页可能仅有摘要或需要登录，未存为全文')
    doi=L.norm(doi); expected=L.norm(m.get('doi',''))
    if kind=='xml' and source.startswith('PMC') and not m.get('title') and m.get('pmcid') and any(text(n).removeprefix('PMC')==m['pmcid'][3:] for n in front.iter('article-id') if n.get('pub-id-type') in ('pmc','pmcid')):
        m['title']=title
    if not title or (expected and expected!=doi) or (not expected and key(title)!=key(m.get('title','')) and not (kind=='xml' and source.startswith('PMC') and m.get('pmcid') and front.findtext('article-id[@pub-id-type="pmc"]','').removeprefix('PMC')==m['pmcid'][3:])):
        raise ValueError(MISMATCH)
    if len(text(body))<450 or len(body.findall('.//p'))<3:raise ValueError('正文过短或不完整，未将摘要当作全文')
    parts=[]
    def add(tag,s):
        if s:parts.append('<'+tag+'>'+html.escape(s)+'</'+tag+'>')
    add('small','LiteratureKing · '+source+' · 正文重排版，非出版页码。图像、表格与公式可能不完整。')
    add('h1',title);add('p',doi);add('p',authors or m.get('authors',''))
    for sec in sections:
        if sec is None:continue
        if sec.tag=='abstract':add('h2','摘要 / Abstract')
        if sec.tag=='back':add('h2','文后资料 / References')
        for n in sec.iter():
            if n.tag not in ('title','h2','h3','h4','p','table','ref','li','pre','figcaption','disp-formula','list-item'):continue
            if any(a.tag in ('table','ref','li','p','figcaption','list-item') for a in n.iterancestors()):continue
            if n.tag=='table':
                rows=[[text(cell) for cell in tr if cell.tag in ('td','th')] for tr in n.iter('tr')]
                if not rows:continue
                if max(map(len,rows))>7 or any(len(s)>130 for row in rows for s in row) or n.xpath('.//*[@rowspan or @colspan]'):
                    for row in rows:add('p',' | '.join(row))
                else:
                    parts.append('<table>')
                    for j,row in enumerate(rows):
                        parts.append('<tr>')
                        for cell in row:add('th' if j==0 else 'td',cell)
                        parts.append('</tr>')
                    parts.append('</table>')
            elif n.tag in ('title','h2','h3','h4'):
                add('h3' if n.tag in ('h3','h4') or n.getparent().tag=='caption' else 'h2',text(n))
            elif n.tag=='ref':add('p',' '.join(' '.join(n.itertext()).split()))
            elif n.tag in ('li','list-item'):add('p','• '+text(n))
            else:
                def inline(z):
                    out=html.escape(z.text or '')
                    for child in z:
                        tag={'italic':'i','bold':'b','strong':'b','em':'i','sub':'sub','sup':'sup','b':'b','i':'i'}.get(child.tag)
                        content=inline(child) if isinstance(child.tag,str) else ''
                        out+=('<'+tag+'>'+content+'</'+tag+'>' if tag else content)+html.escape(child.tail or '')
                    return out
                parts.append('<p>'+inline(n)+'</p>')
    add('small',notice)
    buf=io.BytesIO()
    css="""body{font-family:sans-serif;font-size:11pt;line-height:1.48;color:#162337}
    h1{font-size:18pt;color:#152d4b;line-height:1.25}h2{font-size:14pt;color:#17596b;margin-top:1.1em}
    h3{font-size:12pt;color:#285568}p{margin:0 0 .75em}small{color:#49667a;font-size:9pt}
    table{width:100%;border-collapse:collapse;margin-bottom:10pt;font-size:9pt}
    th,td{padding:4pt;border:0.5pt solid #abc4cc}th{background:#e2f0f3;color:#174858}
    sub,sup{font-size:8pt}"""
    story=fitz.Story(html='<html lang="zh"><body>'+''.join(parts)+'</body></html>',user_css=css)
    with fitz.DocumentWriter(buf) as writer:
        more=True
        for _ in range(400):
            page=writer.begin_page(fitz.Rect(0,0,595,842))
            more,_=story.place(fitz.Rect(45,45,550,797))
            story.draw(page);writer.end_page()
            if not more:break
        if more:raise ValueError('重排页数过多，未保存截断内容')
    with fitz.open(stream=buf.getvalue(),filetype='pdf') as doc:
        for page in doc:
            page.insert_text((45,819),'LITERATUREKING   /   REFLOW                                         '+str(page.number+1)+'  /  '+str(len(doc)),fontsize=8,color=(.25,.38,.47))
        doc.set_metadata(dict(title=title,author=authors[:500],subject='LiteratureKing reflow '+kind))
        return doc.tobytes(deflate=True,garbage=3),('draft' if draft else kind)

def diagnose(exc):
    obj=TURN.get()
    if not obj:return
    code=getattr(getattr(exc,'response',None),'status_code',None)
    if code in (401,403,451):obj.note('部分来源拒绝访问，可尝试机构登录')
    elif code==429:obj.note('来源访问频率受限，请稍后重试')
    elif code==404:return
    elif isinstance(exc,ValueError) and '100 MB' in str(exc):obj.note('文件超过 100 MiB')
    elif code or type(exc).__module__.startswith('httpx'):obj.note('部分来源连接失败或响应超时')
def classify(first,subject='',published=False,arxiv_ok=False,source=''):
    kind='pdf'
    if re.search(r'bioRxiv preprint|medRxiv preprint|preprint \(which|not certified by peer review|preprint version',first[:2000],re.I) or arxiv_ok or source in ('www.biorxiv.org','www.medrxiv.org','arxiv.org'):kind='preprint'
    elif re.search(r'author manuscript|accepted manuscript|accepted version|post-print',first[:1500],re.I):kind='accepted'
    elif 'LiteratureKing reflow' in subject:kind='html'
    elif published or re.search(r'\bversion of record\b',first[:1000],re.I):kind='published'
    return kind

def incoming(raw,url):
    obj=TURN.get()
    if not obj:return raw
    host=urlsplit(url).hostname
    if obj.consider(raw,'pdf',host,published=host in PUBLISHERS):
        if obj.kind=='published' or obj.kind=='preprint':return raw
    return None

class Search:
    def __init__(self,m):
        self.m=m
        self.data=None;self.kind='';self.origin='';self.notes=[];self.urls=[]
        self.visited=set()
    def note(self,msg):
        if msg not in self.notes:self.notes.append(msg)
    def reason(self):
        if self.data:return ''
        if not any(self.m.get(k) for k in ('doi','pmid','pmcid','arxiv')):self.note('缺少可联网核对的 DOI、PMID、PMCID 或 arXiv 编号')
        reason='；'.join(self.notes[:4]) or EMPTY
        return reason+('。可打开 PMC 核对网页正文或下载原版 PDF' if pmc_id(self.m) else '')
    def consider(self,raw,kind,source,published=False,silent=False):
        try:
            if not raw or len(raw)>LIMIT:raise ValueError('文件为空或超过 100 MiB')
            if kind=='pdf' and b'%PDF-' not in raw[:1024]:raise ValueError('来源未返回 PDF')
            if kind=='pmctext':
                source='PMC 网页 · '+pmc_id(self.m)
                raw,_=reflow(pmc_copy(raw,self.m),'xml',self.m,source)
                kind='html'
            elif kind!='pdf':raw,kind=reflow(raw,kind,self.m,source)
            import pymupdf,upgrade
            with pymupdf.open(stream=raw,filetype='pdf') as doc:
                if not doc.is_pdf or not len(doc) or doc.needs_pass:raise ValueError('文件加密或无法打开')
                first=doc[0].get_text(flags=pymupdf.TEXTFLAGS_TEXT & ~pymupdf.TEXT_PRESERVE_LIGATURES)
                doi=L.norm(self.m.get('doi',''))
                title=self.m.get('title','')
                if title in (self.m.get('doi'),self.m.get('pmid'),self.m.get('arxiv'),self.m.get('pmcid')):title=''
                ids=upgrade.candidates(first)
                aid=self.m.get('arxiv','') or (doi.split('arxiv.',1)[1] if doi.startswith('10.48550/arxiv.') else '')
                arxiv_ok=bool(aid and (not doi or doi.startswith('10.48550/arxiv.')) and re.search(r'arxiv\s*:\s*'+re.escape(aid)+r'(?:v\d+)?\b',first,re.I))
                title_ok=len(key(title))>=8 and key(title) in key(first)
                if arxiv_ok and len(key(title))>10 and not title_ok:raise ValueError(MISMATCH)
                legacy=(kind=='pdf' and published and source=='手动选择' and not silent and not ids and
                        len(doc)>1 and confirmed_legacy(self.m,first))
                if not legacy and not arxiv_ok and ((doi and (doi not in ids or (len(key(title))>10 and not title_ok))) or (not doi and not title_ok)):
                    raise ValueError(MISMATCH)
                if re.search(r'(?im)^\s*(supplementary (?:material|information|data|appendix|figures|tables|methods)|supporting information|online supplement|附录|补充材料)\b',first[:550]):
                    raise ValueError('疑似补充材料，未作为正文')
                if silent and (not doi or doi not in ids or (not title_ok and (title or ids!=[doi] or doi not in upgrade.candidates(first[:800])))):raise ValueError(MISMATCH)
                if not title_ok and len(ids)>1 and not arxiv_ok:raise ValueError(MISMATCH)
                upgrade.choose(doc,doi,title)
                if kind=='pdf':
                    kind=classify(first,str(doc.metadata.get('subject','')),published,arxiv_ok,source)
                if not self.m.get('title') and doc.metadata.get('title') and key(doc.metadata['title']) in key(first):self.m['title']=doc.metadata['title']
            if not self.data or RANK[kind]>RANK[self.kind]:
                self.data,self.kind,self.origin=raw,kind,source
            return True
        except Exception as e:
            if not silent:self.note(str(e) if isinstance(e,ValueError) and type(e) is ValueError and len(str(e))<55 and not re.search(r'[/\\]',str(e)) else '文件损坏或格式无法解析')
            return False
    def local(self,path,silent=False):
        try:
            p=Path(path)
            if not p.is_absolute() or str(p).startswith(('\\','//')) or p.suffix.lower() not in ('.pdf','.html','.xml','.htm','.nxml') or not p.is_file() or p.resolve()!=p:raise OSError()
            if p.stat().st_size>LIMIT:
                if not silent:self.note('本地文件超过 100 MiB')
                return
            self.consider(p.read_bytes(),extension(p.name),'本轮工作目录' if silent else '本地原文',silent=silent)
        except (TypeError,ValueError,OSError):
            if not silent:self.note('本地路径不可用或文件格式不支持')
    def online(self):
        import bridge
        token=TURN.set(self)
        try:
            try:
                raw=bridge.resolve(self.m)
                if raw and not self.data:self.consider(raw,'pdf','开放来源')
            except Exception as e:diagnose(e)
            if self.kind in ('published','pdf','accepted'):return
            pmc=self.m.get('pmcid','')
            if re.fullmatch(r'PMC[0-9]+',pmc):
                for url in ('https://www.ebi.ac.uk/europepmc/webservices/rest/'+pmc+'/fullTextXML','https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/?verb=GetRecord&identifier=oai:pubmedcentral.nih.gov:'+pmc[3:]+'&metadataPrefix=pmc',f'https://pmc-oa-opendata.s3.amazonaws.com/{pmc}.1/{pmc}.1.xml'):
                    try:
                        raw=bridge.fetch(url,'text')
                        if raw and self.consider(raw,'xml','PMC · '+pmc):return
                    except Exception as e:diagnose(e)
            for url in list(dict.fromkeys(self.urls))[:4]:
                try:
                    raw=bridge.fetch(url,'text')
                    if raw and self.consider(raw,'html',urlsplit(url).hostname):return
                except Exception as e:diagnose(e)
        finally:TURN.reset(token)
    def run(self,local='',batch='',online=True,known=False):
        if local:self.local(local)
        if not self.data and batch:
            for p in recent(batch):
                self.local(p,True)
                if self.kind=='published':break
        if not self.data and not known:
            if online:self.online()
            else:self.note('本次未启用联网获取')
        return self
    def info(self):
        return dict(kind=self.kind,source=self.origin,at=L.now(),reason=self.reason(),sha=hashlib.sha256(self.data).hexdigest() if self.data else '')

def extension(name):
    if name=='PMC.txt':return 'pmctext'
    ext=Path(name).suffix.lower()
    if ext in ('.xml','.nxml'):return 'xml'
    if ext in ('.html','.htm'):return 'html'
    if ext=='.pdf':return 'pdf'
    raise ValueError('仅支持 PDF、HTML 和 XML')

def summary(row):
    extra=row['extra']
    if isinstance(extra,str):extra=json.loads(extra)
    v=extra.get(FIELD,{})
    if not isinstance(v,dict) or v.get('sha','')!=row['sha']:v={}
    kind=v.get('kind','')
    if row['file']:
        if kind not in LABELS:kind='pdf'
        return dict(kind=kind,label=LABELS[kind],source=v.get('source','本地入库'),at=v.get('at',''),reason='',last=v.get('last',''))
    return dict(kind='',label='缺少原文',pmcid=pmc_id(extra),reason=v.get('reason') or '暂无获取记录，尚未核查原因',at=v.get('at',''))

def stamp(c,i,v):
    row=c.execute('select extra,sha from papers where id=?',(i,)).fetchone()
    if v['sha']!=row['sha']:return
    extra=json.loads(row['extra'])
    if not isinstance(extra.get(FIELD),dict):extra[FIELD]={}
    if v['sha'] and extra.get(FIELD,{}).get('sha')==v['sha'] and RANK.get(extra[FIELD].get('kind'),0)>=RANK[v['kind']]:return
    extra[FIELD]=v
    c.execute('update papers set extra=? where id=?',(L.enc(extra),i))

def retire(c,row,v):
    """Keep one live file. Retain the old bytes only for recovery outside Library."""
    i=row['id']
    if not L.undo250.current():raise ValueError('升级原文需要可撤销事务')
    if RANK.get(v.get('kind'),0)<=RANK[summary(row)['kind']]:raise ValueError('已有同级或更高版本，保留现有原文')
    if c.execute('select 1 from marks where pid=?',(i,)).fetchone():raise ValueError('原文有页内批注，为避免错位未替换')
    if row['file']!='Library/'+row['sha']+'.pdf' or not re.fullmatch('[0-9a-f]{64}',row['sha']):raise ValueError('原文件路径待核查')
    old=L.ROOT/row['file']
    if old.resolve()!=old or not old.is_file() or L.undo250.digest(old)!=row['sha']:raise ValueError('原文件校验失败，已停止替换')
    if c.execute('select 1 from paper_versions where path=? union all select 1 from attachments where path=?',(row['file'],row['file'])).fetchone():raise ValueError('文件被其他条目引用，已保留')
    for n, in c.execute('select name from memberships where pid=?',(i,)).fetchall():L.undo250.remove_links(c,i,n)
    saved=L.ROOT/'Backups'/('原文撤销-'+uuid.uuid4().hex+'.pdf')
    old.rename(saved)
    L.undo250.fs(c,'restore253',[row['sha'],saved.name],lambda:saved.rename(old))
    for table in ('pages','ocr_pages','scan_lines242'):c.execute('delete from '+table+' where pid=?',(i,))

def save(obj,n,event=None,target=None,authorize=None):
    v=obj.info()
    if obj.m.get('extra'):obj.m['extra'].pop(FIELD,None)
    for identifier in ('pmcid','pmid','arxiv'):
        if obj.m.get(identifier):obj.m.setdefault('extra',{})[identifier]=obj.m[identifier]
    def store(raw):
        return L.put(obj.m,n,raw,event,target=target,keep_projects=bool(target),archive_scope=authorize,
                     on_save=lambda c,i:stamp(c,i,v),version253=v)
    warning=v['reason']
    try:r=store(obj.data)
    except ValueError as e:
        if not obj.data:raise
        warning=str(e)
        v=dict(kind='',source='',sha='',at=L.now(),reason=warning)
        r=store(None)
    return r,('' if r['pdf'] and not obj.data else warning)

def action(x,raw=None):
    op=x.get('op')
    if op=='prefs':return prefs()
    if op=='save':return set_prefs(x)
    i=int(x['id'])
    with L.db() as c:
        row=c.execute('select * from papers where id=? and trash=0',(i,)).fetchone()
        if not row:raise ValueError('文献已移除')
        proj=c.execute('select name from memberships where pid=? order by name limit 1',(i,)).fetchone()
    extra=json.loads(row['extra'])
    doi=row['doi']
    if op=='pmc':
        pmc=pmc_id(extra)
        if not pmc:raise ValueError('题录没有有效的 PMCID')
        return webbrowser.open('https://pmc.ncbi.nlm.nih.gov/articles/'+pmc+'/')
    if op=='login':
        url=prefs().get('url')
        if not url:raise ValueError('请先在设置中填写机构入口')
        if '{url}' in url and not doi:raise ValueError('这篇文献缺少 DOI，请先补充或改用普通机构入口')
        return webbrowser.open(portal(url).replace('{url}',quote('https://doi.org/'+doi,safe='')))
    if op=='view':return summary(row)
    if not proj:raise ValueError('请先指定项目')
    m=dict(title=row['title'],doi=doi)
    for k in ('pmcid','pmid','arxiv'):
        if extra.get(k):m[k]=str(extra[k])
    if pmc_id(extra):m['pmcid']=pmc_id(extra)
    obj=Search(m)
    if op=='fetch':obj.online()
    elif op=='local' and raw:
        fmt=extension(x['name'])
        if fmt in ('pmctext','pdf'):m.update(authors=row['authors'],year=row['year'])
        obj.consider(raw,fmt,'手动选择',published=x.get('published') is True)
        if fmt=='pmctext' and not obj.data:raise ValueError(obj.notes[0] if obj.notes else MISMATCH)
    else:raise ValueError('请选择原文')
    if not obj.data and row['file']:return dict(message=obj.reason()+'。保留现有原文',saved=False)
    if obj.data and hashlib.sha256(obj.data).hexdigest()==row['sha']:
        if RANK[obj.kind]>RANK[summary(row)['kind']]:
            with L.undo250.step('确认原文版本'),L.db() as c:
                c.execute('begin immediate')
                stamp(c,i,obj.info())
            return dict(message='确认版本 · '+LABELS[obj.kind]+'，未重复保存',saved=True)
        return dict(message='内容相同，未重复保存',saved=False)
    with L.undo250.step('更新原文'):
        r,warn=save(obj,proj[0],target=i)
    return dict(saved=bool(r['pdf'] and not warn),message=warn or ('已归档 · '+LABELS[obj.kind] if obj.data else obj.reason()))
