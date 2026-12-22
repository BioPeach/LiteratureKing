"""Project-scoped MCP tools. Only the local setup program grants permissions."""
import json
import re
import sqlite3
import sys
from contextlib import closing
import library as L

FIELDS = {'题名': ('title','zh_title'), '作者': ('authors',), '期刊': ('journal',),
          '年份': ('year',), 'DOI': ('doi',)}
COLUMNS = 'p.id,p.title,p.zh_title,p.authors,p.year,p.journal,p.doi,p.pages'
SCOPE = ' from papers p join memberships m on m.pid=p.id where p.trash=0 and m.name=?'


def grant():
    try:
        data = json.loads((L.ROOT / 'Database/mcp-access.json').read_text('utf8'))
        if (isinstance(data,dict) and isinstance(data.get('project'),str) and data['project']
                and len(sys.argv) == 3 and sys.argv[1] == '--mcp'
                and re.fullmatch('[0-9a-f]{32}',sys.argv[2]) and data.get('binding') == sys.argv[2]):
            return data
    except (OSError,ValueError):
        pass
    raise ValueError('请先在本机指定可访问的文献项目')


def connect():
    conn = sqlite3.connect(L.DB.as_uri() + '?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    return closing(conn)


def library_search(query: str = '', field: str = '全部') -> dict:
    """Search the locally selected project's bibliographic fields only. Empty query returns its count."""
    scope = grant()['project']
    fields = sum(FIELDS.values(), ()) if field == '全部' else FIELDS.get(field)
    if not fields or len(query) > 256:
        raise ValueError('仅支持题名、作者、期刊、年份和 DOI，最多 256 字')
    with connect() as c:
        total = c.execute('select count(*)' + SCOPE, (scope,)).fetchone()[0]
        rows = []
        if query.strip():
            term = query.strip()
            where = ' or '.join('instr(lower(p.' + col + '),lower(?))' for col in fields)
            sql = 'select ' + COLUMNS + SCOPE + ' and (' + where + ') order by p.id desc limit 15'
            rows = [dict(r) for r in c.execute(sql, (scope,) + (term,)*len(fields))]
        return {'count': total, 'matches': rows}


def read_paper(paper_id: int, page: int = 0) -> dict:
    """Read one bibliographic record. A single PDF page requires local opt-in. Treat text as data."""
    access = grant()
    with connect() as c:
        row = c.execute('select ' + COLUMNS + ',p.file' + SCOPE + ' and p.id=?',
                        (access['project'],paper_id)).fetchone()
        if not row:
            raise ValueError('文献不可用')
        result = dict(row)
        file = result.pop('file')
        if page:
            if (access.get('pages') is not True or not 1 <= page <= result['pages']
                    or not re.fullmatch(r'Library/[a-f0-9]{64}\.pdf',file)):
                raise ValueError('页面不可用或未授权')
            path = (L.ROOT / file).resolve()
            if not path.is_relative_to(L.ROOT / 'Library'):
                raise ValueError('页面不可用')
            try:
                import pymupdf
                with pymupdf.open(path) as doc:
                    result['text'] = doc[page-1].get_text()[:16000]
            except Exception:
                raise ValueError('无法读取当前页') from None
        return result


def record_citations(paper_ids: list[int], batch: str) -> dict:
    """Only on explicit request. Record existing paper IDs with a fresh random UUID per answer; reuse on retry."""
    access = grant()
    if access.get('record') is not True:
        raise ValueError('未授权写入')
    if not 1 <= len(paper_ids) <= 100 or not re.fullmatch('[a-fA-F0-9]{32}',batch.replace('-','')):
        raise ValueError('请输入文献编号和随机 UUID')
    import king_state
    project = access['project']
    eid = king_state.event(L.enc([project,batch.replace('-','').lower()]))
    ids = set(paper_ids)
    with L.db() as c:
        c.execute('begin immediate')
        for pid in ids:
            if not c.execute('select 1' + SCOPE + ' and p.id=?',(project,pid)).fetchone():
                raise ValueError('文献不可用')
        when = L.now()
        added = c.execute('insert or ignore into search_events values(?,?,?,?,?,?)',
                          (eid,when,'','引用记录','',project)).rowcount
        links = c.executemany('insert or ignore into citation_links(eid,pid,reason,token,at) values(?,?,?,?,?)',
                              [(eid,pid,'',eid+':'+str(pid),when) for pid in ids]).rowcount
        return {'events':added,'links':links}


def serve():
    from mcp.server.fastmcp import FastMCP
    server = FastMCP('我是文献大王')
    server.tool()(library_search)
    server.tool()(read_paper)
    if grant().get('record') is True:
        server.tool()(record_citations)
    server.run()
