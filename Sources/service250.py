"""Desktop-only settings. Keep assistant state and API credentials outside snapshots."""
import threading,json
import library as L
import smart250,plugins250
lock=threading.RLock()
def api(x):
    op=x.get('op')
    if op in ('model','saveModel','expand'):return smart250.run(x)
    if op=='companion':
        import assist243
        h=assist243.harness()
        with L.db() as c:
            if not c.execute('select 1 from projects where name=?',(x['project'],)).fetchone():raise ValueError('请指定有效项目')
        frozen=(L.ROOT/'KingTools.exe').exists()
        plugin=L.ROOT/('Sources' if frozen else 'app')/'assets243/harness250.mjs'
        if not plugin.is_file():plugin=L.APP/'assets243/harness250.mjs'
        args=['--dsh-final'] if frozen else ['-X','utf8',str(L.ROOT/'app/archive250.py')]
        cfg=dict(project=x['project'],command=h['command'],args=args)
        return "- id: literature-king-final\n  name: "+json.dumps(plugin.resolve().as_uri(),ensure_ascii=False)+"\n  config:\n"+''.join('    '+k+': '+json.dumps(v,ensure_ascii=False)+'\n' for k,v in cfg.items())
    with lock:return plugins250.setup(x)
