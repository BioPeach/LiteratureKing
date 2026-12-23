"""Local metadata and bounded extraction helpers shared by drag & drop and indexing."""
import re, io, zipfile, posixpath
from pathlib import Path
from lxml import etree as ET

def enrich(m):
    e=m.setdefault('extra',{})
    # Preserve affiliations and names exactly as received, including consortia.
    if not e.get('creators') and isinstance(m.get('authors'),str) and m['authors'].strip():
        names=[n.strip() for n in re.split(r'[;；]',m['authors']) if n.strip()]
        def creator(n):
            if n.count(',')==1 and not re.search('consortium|collaboration|group|committee|network|联合|协作|学会|et al',n,re.I):
                last,first=[v.strip() for v in n.split(',')]
                if last and first and len(first.split())<=3 and len(last.split())<=2 and not re.search(r'\b(Jr|Sr|II|III)\.?$',first):
                    return dict(creatorType='author',lastName=last,firstName=first)
            return dict(creatorType='author',name=n)
        if all(n.count(',')==1 or re.search(r'[一-龥]|consortium|group|committee|collaboration',n,re.I) for n in names):e['creators']=[creator(n) for n in names]
    if not e.get('keywords') and m.get('keywords'):e['keywords']=m['keywords']
    return m

def pdf_fields(doc):
    body='\n'.join(p.get_text() for p in (doc[i] for i in range(min(2,len(doc)))))
    body=re.sub(r'(?<=[一-龥])[ \t]+(?=[一-龥])','',body)
    keys=re.search(r'(?im)^\s*(?:key\s*words?|关键词|關鍵詞|主题词)[ \t]*[:：—·]?[ \t]*\n?[ \t]*([^\n]{2,340})',body)
    abstract=re.search(r'(?is)(?:^|\n)\s*(?:abstract|摘要|摘\s*要)\s*[:：—]?\s*(.{25,4500}?)(?=\n\s*(?:key\s*words?|关键词|主题词|[1一.、 ]{0,5}(?:introduction|引言|前言|背景|background))\b)',body)
    fields={}
    if keys:fields['keywords']=keys[1].strip()
    if abstract:fields['abstract']=' '.join(abstract[1].split())
    return fields

def local_ocr(page):
    from rapidocr_onnxruntime import RapidOCR
    import library as L
    return L.scan_page(page,RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1))[0]

def zip_text(source):
    # No extraction to disk, no scripts, nested archives, links or Office macros.
    data=[]
    with zipfile.ZipFile(source) as z:
        files=z.infolist()
        if len(files)>512:raise ValueError('压缩包成员过多')
        left=8*1024**2
        for f in files:
            name=f.filename
            if f.is_dir() or f.flag_bits&1 or '..' in Path(name).parts or name.startswith(('/','\\')):continue
            if Path(name).suffix.lower() not in ('.txt','.tsv','.md','.csv'):continue
            if f.file_size>min(2*1024**2,left) or f.file_size>max(f.compress_size,1)*120:continue
            text=z.read(f).decode('utf8','replace')
            if '\0' in text:continue
            left-=f.file_size
            data.append((Path(name).name,text))
    return data

def ppt_text(path):
    with zipfile.ZipFile(path) as z:
        def xml(member):
            if z.getinfo(member).file_size>8*1024**2:raise ValueError('演示文稿页面过大')
            return ET.fromstring(z.read(member),parser=ET.XMLParser(resolve_entities=False,no_network=True,load_dtd=False))
        refs={r.get('Id'):r.get('Target','') for r in xml('ppt/_rels/presentation.xml.rels') if r.get('TargetMode')!='External'}
        ids=xml('ppt/presentation.xml').findall('{*}sldIdLst/{*}sldId')
        if len(ids)>500:raise ValueError('演示文稿页数超过上限')
        parts=[]
        for i,sid in enumerate(ids,1):
            target=refs.get(sid.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'),'')
            path=posixpath.normpath(posixpath.join('ppt',target)).lstrip('/')
            if not re.fullmatch(r'ppt/slides/slide\d+\.xml',path):continue
            slide=xml(path)
            if slide.get('show') in ('0','false'):continue
            for idx,box in enumerate(slide.findall('.//{*}sp'),1):
                t='\n'.join(''.join(p.itertext()) for p in box.findall('.//{*}p'))
                if t.strip():parts.append((f'第 {i} 页 · 文本框 {idx}',t))
            for idx,box in enumerate(slide.findall('.//{*}tbl'),1):
                t=' '.join(p.text or '' for p in box.findall('.//{*}t'))
                if t.strip():parts.append((f'第 {i} 页 · 表格 {idx}',t))
    return parts

def text(kind,path):
    suffix=path.suffix.lower()
    if suffix=='.zip':return zip_text(path)
    if suffix=='.pptx':return ppt_text(path)
    import pymupdf as fitz,library as L
    with fitz.open(path) as doc:
        data=[];engine=None
        for p in doc:
            raw=p.get_text()
            if L.needs_ocr(p,raw):
                try:
                    if not engine:
                        from rapidocr_onnxruntime import RapidOCR
                        engine=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1)
                    ocr=L.scan_page(p,engine)[0]
                    if len(ocr)>len(raw):raw=ocr
                except Exception:pass
            data.append(('第 '+str(p.number+1)+' 页',raw))
        return data

def location(label,t,a):
    before=t[:a]
    line=before.count('\n')+1
    if '.xlsx · ' in label.lower():
        n=before.rsplit('\n',1)[-1].count('\t')+1
        col=''
        while n:
            n,r=divmod(n-1,26)
            col=chr(65+r)+col
        return f'{label} · {col}{line}'
    return f'{label} · 第 {line} 行' if '\n' in t else label
