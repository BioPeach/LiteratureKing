"""Contract v1. All calls pass one project, grant and result filter. No third-party code runs here."""
import hashlib,json,os,re,secrets,sys,uuid,sqlite3
from contextlib import closing
import library as L
OPS={'library.count':'统计所授权项目','library.search':'搜索中英文题名','paper.metadata':'读取公开题录字段'}
DEMO=dict(api=1,id='demo.titles',name='题名速查',permissions=['library.count','library.search','paper.metadata'])
def path():return L.ROOT/'Database/plugins250.json'
def manifest(m):
    if type(m)!=dict or set(m)!={'api','id','name','permissions'} or type(m['api'])!=int or m['api']!=1:raise ValueError('仅支持插件契约 v1 的四个清单字段')
    if not isinstance(m['id'],str) or not re.fullmatch('[a-z][a-z0-9.-]{2,60}',m['id']):raise ValueError('插件标识无效')
    if not isinstance(m['name'],str) or not re.fullmatch(r'[\w .（）()-]{1,48}',m['name']):raise ValueError('插件名称无效')
    ops=m['permissions']
    if type(ops)!=list or not 1<=len(ops)<=len(OPS) or not all(isinstance(k,str) and k in OPS for k in ops) or len(set(ops))!=len(ops):raise ValueError('包含未知或重复权限')
    return m
def installed():
    return json.loads(path().read_text('utf8')) if path().is_file() else {}
def persist(v):
    tmp=path().with_suffix('.'+uuid.uuid4().hex+'.tmp')
    tmp.write_text(L.enc(v),'utf8')
    os.replace(tmp,path())
def fingerprint(t):return hashlib.sha256(t.encode()).hexdigest()
def remove_scope(name):
    data=installed()
    drop=[k for k,r in data.items() if r['project']==name or r['project'].startswith(name+'/')]
    for k in drop:del data[k]
    if drop:persist(data)
def setup(x):
    db=installed()
    with L.db() as c:projects=[p for p, in c.execute('select name from projects order by name')]
    op=x['op']
    if op=='plugins':return dict(ops=OPS,example=DEMO,projects=projects,plugins=[dict(manifest=v['manifest'],project=v['project']) for v in db.values()])
    if op=='inspect':return manifest(x['manifest'])
    if op=='revoke':
        db.pop(x['id'],None);persist(db)
        return True
    if op=='install':
        m=manifest(x['manifest'])
        if x['project'] not in projects or x.get('confirm') is not True:raise ValueError('请确认插件和项目范围')
        if m['id'] in db:raise ValueError('已安装同名插件，需先撤销旧授权')
        key=secrets.token_urlsafe(32)
        db[m['id']]=dict(manifest=m,project=x['project'],digest=fingerprint(key))
        persist(db)
        return dict(key=key)
    if op=='runPlugin':return dispatch(x['request'],local=True)
    raise ValueError('未知操作')

def dispatch(request,*,local=False):
    if type(request)!=dict or set(request)-{'api','id','method','params','key'} or type(request.get('api')) is not int or request['api']!=1:raise ValueError('无效请求')
    grant=installed().get(request.get('id'))
    if not grant or not local and not secrets.compare_digest(grant['digest'],fingerprint(request.get('key',''))):raise ValueError('插件授权无效')
    op=request.get('method')
    if op not in manifest(grant['manifest'])['permissions']:raise ValueError('未授予该权限')
    p=request.get('params',{})
    if type(p)!=dict or set(p)!=set({'library.count':[],'library.search':['query'],'paper.metadata':['paper_id']}[op]):raise ValueError('参数不符合契约')
    suffix=' from papers p join memberships m on p.id=m.pid where p.trash=0 and m.name=?'
    args=[grant['project']]
    fields='p.id,p.title,p.zh_title,p.year,p.journal,p.doi,p.authors'
    if op=='library.count':fields='count(*) as total'
    elif op=='library.search':
        if not isinstance(p['query'],str) or not 1<=len(p['query'].strip())<=160:raise ValueError('请输入题名关键词')
        suffix+=' and (instr(lower(p.title),lower(?)) or instr(lower(p.zh_title),lower(?))) order by p.id desc limit 30'
        args.extend([p['query'].strip()]*2)
    else:
        if type(p['paper_id'])!=int or p['paper_id']<1:raise ValueError('文献编号无效')
        suffix+=' and p.id=?'
        args.append(p['paper_id'])
    with closing(sqlite3.connect(L.DB.as_uri()+'?mode=ro',uri=True,timeout=3)) as c:
        c.row_factory=sqlite3.Row
        rows=[dict(r) for r in c.execute('select '+fields+suffix,args)]
    return dict(api=1,result=rows)

def main():
    try:
        raw=sys.stdin.buffer.readline(65537)
        if len(raw)>65536:raise ValueError()
        result=dispatch(json.loads(raw.decode('utf8')))
    except Exception:result={'api':1,'error':'Request denied or invalid'}
    print(json.dumps(result,ensure_ascii=True))
if __name__=='__main__':main()
