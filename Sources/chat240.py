"""Read only Codex sidebar names. Never persist a session path or id."""
import json,os,sqlite3,re
from pathlib import Path
from contextlib import closing
HOME=Path(os.getenv('CODEX_HOME') or Path.home()/'.codex')
def valid(t):
 return isinstance(t,str) and 0<len(t.strip())<=160 and not re.search(r'[\r\n]|https?://|[a-zA-Z]:[\\/]|# Files mentioned|[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}',t)
def lookup(key):
 if not key:return ''
 try:
  latest=''
  with (HOME/'session_index.jsonl').open(encoding='utf8') as f:
   for line in f:
    if key not in line:continue
    try:d=json.loads(line)
    except ValueError:continue
    if d.get('id')==key:latest=d.get('thread_name')
  if valid(latest):return latest.strip()
 except OSError:pass
 return ''
def group(t):
 return re.sub(r'(?:\s*(?:\([0-9]+\)|（[0-9]+）))+\s*$','',t.strip()).strip() or t.strip()
def save(token,key):
 name=group(lookup(key))
 if not name or not token:return
 import king_state as K
 with closing(sqlite3.connect(K.DB.as_uri()+'?mode=rw',uri=True,timeout=2)) as c,c:
  c.execute("delete from event_names where added<datetime('now','-7 days') and eid not in (select eid from search_events)")
  c.execute("insert or ignore into event_names(eid,name) select eid,? from search_events where eid=?",(name,K.event(token)))
