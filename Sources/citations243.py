"""Whitelist bibliographic fields. Never serialize a whole database row or 'extra'."""
import csv
import io
import json
import re
import library as L


def text(v):
    return ' '.join(str(v or '').split())


def names(raw, creators, order):
    if isinstance(creators, list) and creators:
        out = []
        for x in creators:
            if not isinstance(x, dict) or x.get('creatorType', 'author') != 'author':
                continue
            if x.get('lastName'):
                out.append(dict(family=text(x['lastName']), given=text(x.get('firstName'))))
            elif x.get('name'):
                out.append(dict(literal=text(x['name'])))
        if out:
            return out
    out = []
    pieces = re.split(r'\s*(?:[;；、]|\s+and\s+)\s*', raw, flags=re.I)
    if len(pieces)==1 and (raw.count(',')>=2 or '，' in raw or re.match(r'^[^,]+ [^,]+, *[^,]+ [^,]+$',raw)):
        pieces = re.split('[,，]',raw)
    for name in pieces:
        name = name.strip(' {}')
        if not name: continue
        words = name.split()
        if order=='literal' or re.search(r'[\u3400-\u9fff]|\b(group|team|consortium|collaboration|committee|society|organization|et al)\b',name,re.I):
            out.append(dict(literal=name))
        elif ',' in name:
            a,b = name.split(',',1)
            out.append(dict(family=a.strip(),given=b.strip()))
        elif len(words)<2:
            out.append(dict(literal=name))
        else:
            if order=='family' or (order=='auto' and re.fullmatch(r'(?:[A-Z]\.?){1,3}',words[-1])):
                family,given = words[0],' '.join(words[1:])
            else:
                cut=len(words)-1
                while cut>1 and words[cut-1].lower() in ('de','la','van','von','der','del','den','da'): cut-=1
                family,given = ' '.join(words[cut:]),' '.join(words[:cut])
            if re.fullmatch(r'[A-Z]{2,4}',given):given=' '.join(given)
            out.append(dict(family=family,given=given))
    return out


def metadata(r,order):
    e = json.loads(r['extra'] or '{}')
    def get(*keys):
        return next((text(e[k]) for k in keys if text(e.get(k))), '')
    kind=get('itemType','kind','ENTRYTYPE')
    typ={'book':'book','bookSection':'chapter','incollection':'chapter','conferencePaper':'paper-conference','inproceedings':'paper-conference','webpage':'webpage','report':'report','thesis':'thesis','preprint':'article','patent':'patent','dataset':'dataset'}.get(kind,'article-journal')
    a=names(text(r['authors']),e.get('creators'),order)
    date=get('date','publicationDate')
    yr=re.search(r'\b\d{4}\b',text(r['year']) or date)
    parts=[int(yr[0])] if yr else []
    m=re.match(r'(\d{4})[-/.年](\d{1,2})(?:[-/.月](\d{1,2}))?',date)
    if m and 1<=int(m[2])<=12 and (not parts or parts[0]==int(m[1])):
        parts=[int(m[1]),int(m[2])]
        if m[3] and 1<=int(m[3])<=31:parts.append(int(m[3]))
    pmid=get('pmid','PMID')
    pmc=get('pmcid','PMCID')
    doi=L.norm(r['doi'] or get('DOI'))
    data={'id':str(r['id']),'type':typ,'title':text(r['title']),'author':a,
          'container-title':text(r['journal']) or get('publicationTitle','bookTitle','proceedingsTitle'),
          'container-title-short':get('journalAbbreviation','journalAbbr','isoAbbreviation'),
          'DOI':doi,'PMID':pmid if pmid.isdigit() else '', 'PMCID':pmc.upper() if re.fullmatch(r'PMC\d+',pmc,re.I) else '',
          'issued':{'date-parts':[parts]} if parts else None,
          'volume':get('volume'),'issue':get('issue','number'),'page':get('pages','page','articleNumber','elocationId'),
          'publisher':get('publisher','institution','university'),'publisher-place':get('place'),
          'edition':get('edition'),'ISBN':get('ISBN','isbn'),'ISSN':get('ISSN','issn','eISSN'),
          'language':get('language'),'abstract':text(r['abstract']),'keyword':get('keywords')}
    return {k:v for k,v in data.items() if v}


def author(x,short=False):
    if 'literal' in x:return x['literal']
    given=x.get('given','')
    if short:given=''.join(w[0].upper() for w in re.split(r'[\s.\-]+',given) if w)
    return x['family']+((' ' if short else ', ')+given if given else '')


def field(x):
    return x.get('issued',{}).get('date-parts',[[]])[0]


def encode(x,fmt):
    get=lambda k:x.get(k,'')
    names=x.get('author',[])
    pub=get('container-title')
    year=' '.join(map(str,field(x)[:1]))
    dp=field(x)
    date=year
    if len(dp)>1:date+=' '+'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[dp[1]-1]
    if len(dp)>2:date+=' '+str(dp[2])
    page=re.split(r'\s*[-–—]+\s*',get('page'),maxsplit=1)
    end=page[1] if len(page)>1 else ''
    if fmt in ('nbib','medline'):
        pairs=[('PMID',get('PMID')),('IS',get('ISSN')),('VI',get('volume')),('IP',get('issue')),('DP',date),('TI',x['title']),('PG',get('page')),('AB',get('abstract'))]
        for n in names:
            if 'literal' in n and ' ' in n['literal']:pairs.append(('CN',author(n)))
            else:pairs.extend([('FAU',author(n)),('AU',author(n,True))])
        pairs.extend([('LA',get('language')),('TA',get('container-title-short')),('JT',pub),('PMC',get('PMCID')),('AID',get('DOI')+' [doi]' if get('DOI') else '')])
        return '\n'.join(f'{k:<4}- {v}' for k,v in pairs if v)
    if fmt=='ris':
        typ={'book':'BOOK','chapter':'CHAP','paper-conference':'CONF','report':'RPRT','webpage':'ELEC','thesis':'THES','dataset':'DATA'}.get(x['type'],'JOUR')
        pairs=[('TY',typ),('TI',x['title']),*(('AU',author(n)) for n in names),('PY',year),('JO' if typ=='JOUR' else 'T2',pub),('VL',get('volume')),('IS',get('issue')),('SP',page[0]),('EP',end),('SN',get('ISSN') or get('ISBN')),('PB',get('publisher')),('DO',get('DOI')),('AN',get('PMID')),('AB',get('abstract'))]
        return '\n'.join(k+'  - '+v for k,v in pairs if v)+'\nER  - '
    if fmt=='endnote':
        typ={'book':'Book','chapter':'Book Section','paper-conference':'Conference Paper','report':'Report','thesis':'Thesis'}.get(x['type'],'Journal Article')
        pairs=[('0',typ),('T',x['title']),*(('A',author(n)) for n in names),('D',year),('J' if typ=='Journal Article' else 'B',pub),('V',get('volume')),('N',get('issue')),('P',get('page')),('R',get('DOI')),('M',get('PMID')),('X',get('abstract'))]
        return '\n'.join('%'+k+' '+v for k,v in pairs if v)
    if fmt=='bib':
        typ={'book':'book','chapter':'incollection','paper-conference':'inproceedings','report':'techreport','thesis':'phdthesis','webpage':'misc','dataset':'misc'}.get(x['type'],'article')
        def tex(s):
            return re.sub(r'[\\{}%#&_$^~]',lambda m:{'\\':r'\textbackslash{}','^':r'\textasciicircum{}','~':r'\textasciitilde{}'}.get(m[0],'\\'+m[0]),s)
        fields={'title':tex(x['title']),'author':' and '.join(('{'+tex(author(n))+'}' if 'literal' in n else tex(author(n))) for n in names),'year':year,'journal' if typ=='article' else 'booktitle':tex(pub),'volume':tex(get('volume')),'number':tex(get('issue')),'pages':'--'.join(map(tex,page)),'doi':tex(get('DOI')),'publisher':tex(get('publisher')),'abstract':tex(get('abstract')),'keywords':tex(get('keyword')),'pmid':get('PMID')}
        return '@'+typ+'{king'+x['id']+',\n'+',\n'.join('  '+k+' = {'+v+'}' for k,v in fields.items() if v)+'\n}'
    raise ValueError('导出格式无效')


def export(x):
    fmt=x.get('format','csl')
    ids=x.get('ids')
    order=x.get('order','auto')
    if x.get('scope')=='results':
        args=x['search']
        ids=L.search(**{k:v for k,v in args.items() if k in ('q','field','scope','advanced','sort')},ids_only=True)
    elif x.get('scope')=='all':
        with L.db() as c:ids=[r[0] for r in c.execute('select id from papers where trash=0 order by id desc')]
    if not isinstance(ids,list) or not ids or any(type(i)!=int for i in ids):raise ValueError('没有可导出的文献')
    ids=list(dict.fromkeys(ids))
    if len(ids)>10000:raise ValueError('一次最多导出 10,000 篇，请先筛选')
    records=[]
    with L.db() as c:
        c.execute('begin')
        for pos in range(0,len(ids),400):
            group=ids[pos:pos+400]
            sql='select id,title,authors,journal,year,doi,abstract,extra from papers where trash=0 and id in ('+','.join('?'*len(group))+')'
            rows={r['id']:r for r in c.execute(sql,group)}
            records.extend(metadata(rows[i],order) for i in group if i in rows)
    if len(records)!=len(ids):raise ValueError('有题录已移入回收站，请刷新后重选')
    missing=sum('PMID' not in x for x in records)
    out=dict(count=len(records),noPmid=missing,incomplete=sum(not all(k in d for k in ('issued','author')) for d in records))
    if fmt=='csl':out['records']=records
    elif fmt=='pmid':
        numbers=list(dict.fromkeys(x['PMID'] for x in records if 'PMID' in x))
        out.update(count=len(numbers),text='\n'.join(numbers))
    elif fmt=='csv':
        buf=io.StringIO(newline='')
        writer=csv.writer(buf)
        writer.writerow(['PMID','Title','Authors','Journal/Book','Publication Year','Volume','Issue','Pages','PMCID','DOI','Abstract'])
        for r in records:
            values=[r.get('PMID',''),r['title'],'; '.join(map(author,r.get('author',[]))),r.get('container-title',''),str((field(r) or [''])[0])]+[r.get(k,'') for k in ('volume','issue','page','PMCID','DOI','abstract')]
            writer.writerow([("'"+s if re.match(r'[=+@-]',s) else s) for s in values])
        out['text']=buf.getvalue()
    else:out['text']='\n\n'.join(encode(r,fmt) for r in records)+'\n'
    return out
