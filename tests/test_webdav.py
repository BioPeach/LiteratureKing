from pathlib import Path
import tempfile,sys,shutil,os,hashlib,json,threading,traceback
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from contextlib import contextmanager
tmp=tempfile.TemporaryDirectory()
root=Path(tmp.name);src=root/'clone'/'Sources';src.mkdir(parents=True)
for p in (Path(__file__).resolve().parents[1]/'Sources').glob('*.py'):shutil.copy(p,src)
sys.path.insert(0,str(src))
import library as L,sync243,phase,upgrade,richnotes,pymupdf,king_state
db={}
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def reply(self,status,data=b''):
  self.send_response(status)
  if self.path in db:self.send_header('ETag','"'+hashlib.sha256(db[self.path]).hexdigest()+'"')
  self.send_header('Content-Length',str(len(data)));self.end_headers()
  if data:self.wfile.write(data)
 def do_PROPFIND(self):self.reply(207)
 def do_MKCOL(self):self.reply(201)
 def do_HEAD(self):self.reply(200 if self.path in db else 404)
 def do_PUT(self):
  if self.path in db and (self.headers.get('If-None-Match') or self.headers.get('If-Match') and self.headers['If-Match']!='"'+hashlib.sha256(db[self.path]).hexdigest()+'"'):return self.reply(412)
  db[self.path]=self.rfile.read(int(self.headers['Content-Length']));self.reply(201)
 def do_GET(self):self.reply(200 if self.path in db else 404,db.get(self.path,b''))
srv=ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=srv.serve_forever,daemon=True).start()
conn=dict(address='http://127.0.0.1:'+str(srv.server_port)+'/dav',user='test',password='Fake243')
def run(op,**extra):return sync243.run(dict(conn,op=op,**extra))
def device(tag):
 L.ROOT=root/tag;L.ROOT.mkdir(exist_ok=True);L.DB=L.ROOT/'Database/library.sqlite3'
 phase.ROOT=L.ROOT;phase.DB=L.DB
 king_state.DB=L.DB
 assert L.ROOT.is_relative_to(root)
 L.init()
def sync(d):
 st=run('check')
 print(d,st['action'],st['count'],st['other'])
 assert st['action']==d
 return run(d,**st)
device('A');run('test')
doc=pymupdf.open();doc.new_page().insert_text((40,40),'This is a sample for 243');pdf=doc.tobytes()
i=L.put({'title':'Mock paper','authors':'Helga Weber','year':'2024','extra':{'pages':'20-45'}},'Example',pdf)['id']
f=root/'Me.csv';f.write_text('A,B');upgrade.attach(i,str(f),'check example values')
with L.db() as c:
 c.execute("update papers set note='sample one' where id=?",(i,))
 richnotes.save(c,i,'sample one','<b>sample one</b>')
 c.execute('insert into marks values(1,?,1,?,?,?)',(i,'[]','red','test'))
 c.execute("insert into favfolders values(1,NULL,'Sample')")
 c.execute('insert into favlinks values(1,?)',(i,))
sync('push')
device('B');sync('pull')
assert richnotes.get(i)['rich']=='<b>sample one</b>'
assert L.detail(i)['marks'][0]['comment']=='test' and upgrade.files(i,True)[0]['verified']
assert run('check')['action']=='same'
L.put({'title':'Sample on B'},'New');sync('push')
device('A');sync('pull')
assert len(L.search())==2
L.put({'title':'Sample on A'},'New');sync('push')
device('B');L.put({'title':'Conflict on B'},'New')
st=run('check');assert st['action']=='conflict'
try:run('pull',**st);assert False
except ValueError:pass
run('pull',resolve=True,**st)
assert run('check')['action']=='same'
device('A')
with L.db() as c:c.execute("update papers set abstract='Device A' where id=1")
sync('push')
device('B')
with L.db() as c:c.execute("update papers set abstract='Device B' where id=2")
st=run('check');assert st['action']=='conflict'
run('merge',resolve=True,**st)
assert L.detail(1)['abstract']=='Device A' and L.detail(2)['abstract']=='Device B'
sync('push')
device('A');sync('pull')
assert L.detail(1)['abstract']=='Device A' and L.detail(2)['abstract']=='Device B'
print('Three-way merge of changes on different papers passed')
with L.db() as c:c.execute("update papers set abstract='Remote conflict' where id=1")
sync('push')
device('B')
with L.db() as c:c.execute("update papers set abstract='Keep local' where id=1")
st=run('check');assert st['action']=='conflict'
try:run('merge',resolve=True,**st);assert False
except ValueError:pass
assert L.detail(1)['abstract']=='Keep local'
print('Conflicting edits to same record refused without data loss')
assert all(b'Fake243' not in content for content in db.values())
print('WebDAV initial transfer, file checks, reverse sync, conflict resolution passed')
srv.shutdown();srv.server_close();tmp.cleanup()
