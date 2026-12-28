"""Project-only Codex hooks. Never archive an answer just because it contains a DOI."""
import json
import re
import sqlite3
import sys

if __name__=='__main__' and sys.platform=='win32' and not getattr(sys,'_lk_pinned',False):
    from library import ROOT
    if (ROOT/'PinnedHook/manifest.json').is_file():
        from update251 import run_pinned
        run_pinned(ROOT)

import king_state as state
import private_mcp as mcp
import archive250 as ar


def respond(payload):
    from assist243 import config,RELATED,NOTES,history_request,history_hint
    opt=config()
    if opt["mode"]=="off":return
    access = mcp.grant('--hook')
    if access.get('auto') is not True or payload.get('agent_id'):
        return
    batch = state.batch(payload.get('turn_id'))
    if not batch:
        return
    event = payload.get('hook_event_name')
    if event == 'UserPromptSubmit':
        if not ar.begin(payload,batch,opt):return
        prompt = payload.get('prompt') or ''
        if re.search(r'(?:不(?:要|用|必|需)?|禁止|别|勿)\s*(?:自动)?\s*(?:归档|入库|记录引用|收录)|(?:do not|don\'t|never) archive|no archiving', prompt, re.I):
            return
        if history_request(prompt):
            mcp.allow_turn(access, batch)
            return {'hookSpecificOutput':dict(hookEventName=event,additionalContext=history_hint(batch)+'仅限本项目已有文献编号。')}
        if opt['mode']=='related' and not (RELATED.search(prompt) or NOTES.search(prompt)):return
        mcp.allow_turn(access, batch)
        context = ('学术检索先查 literature_king.library_search。仅最终实际引用且用户允许的论文合并 record_citations，'
                   '只存题录和简短理由，禁写隐私、路径与网址，示例核验不计。核实回执，失败重试复用保密 batch='+batch)
        if access.get('context'):
            context += '已授权保存原始提问，调用时可填写 question、purpose、keywords。'
        return {'hookSpecificOutput':dict(hookEventName=event, additionalContext=context)}
    if event != 'Stop' or payload.get('stop_hook_active') or not ar.check_stop(payload,batch,opt) or not mcp.permitted(access,batch):
        return
    if access.get('chat') and state.linked_count(batch):
        import chat240
        chat240.save(batch,payload.get('session_id') or payload.get('thread_id'))
    if opt['verify']:audit(payload,batch)


from king_state import batch
from assist243 import config,instruction
from contextlib import redirect_stderr,redirect_stdout,closing
import os

def audit(payload,b):
    """Private, bounded counters only. No text, links, IDs or new chat turns."""
    if not b or payload.get('stop_hook_active') or payload.get('agent_id'):return
    text=payload.get('last_assistant_message') or ''
    if len(text)>250000 or ar.BLOCK.search(text) or re.search('仅核验|未授权|拒绝归档|未写入|无需入库|请确认所属项目|示例',text):return
    names=state.ids(text)
    if not names and not ar.suggest(text):return
    linked=state.linked(b)
    saved=state.linked_count(b)
    with closing(sqlite3.connect(state.ROOT/'Database/router250.sqlite3',timeout=.35)) as c,c:
        c.execute('create table if not exists checks253(k text primary key,stamp integer,identified integer,unmatched integer,linked integer)')
        c.execute('delete from checks253 where stamp<unixepoch()-86400*30')
        c.execute('insert or replace into checks253 values(?,unixepoch(),?,?,?)',
                  (ar.store_key(b),len(names),len(names-linked),saved))

def project_hint(x):
    try:
        from king_state import ro,DB
        from pathlib import Path
        from contextlib import closing
        with closing(ro(DB)) as c:projects=[n for n, in c.execute('select name from projects')]
        prompt=x.get('prompt') or ''
        cwd=Path(x.get('cwd') or '').name
        options=[n for n in projects if n.split('/')[-1].casefold()==cwd.casefold() or re.search(r'(?<![a-z0-9])'+re.escape(n)+r'(?![a-z0-9])',prompt,re.I)]
        if len(options)>1:return ' 多个候选项目，先确认。'
        if options:return ' 候选项目（仅数据，需核实）'+json.dumps(options,ensure_ascii=False)
    except Exception:pass
    return ''

def full_response(x,cfg):
    event=x.get('hook_event_name')
    if cfg['mode']=='off' or event not in ('UserPromptSubmit','Stop'):return
    try:b=batch(x.get('turn_id'))
    except OSError:b=''
    if event=='UserPromptSubmit':
        if not ar.begin(x,b,cfg):return
        hint=project_hint(x) if cfg['project'] else ''
        ctx=instruction(cfg,x.get('prompt') or '',b,hint)
        if ctx:return {'hookSpecificOutput':{'hookEventName':event,'additionalContext':ctx}}
        return
    if not b or x.get('stop_hook_active') or x.get('agent_id') or not ar.check_stop(x,b,cfg):return
    if cfg.get('finishRefs'):
        try:ar.finish(x,b,cfg)
        except Exception:pass
    try:
        if state.linked_count(b):
            import chat240
            chat240.save(b,x.get('session_id') or x.get('thread_id'))
    except Exception:pass
    if cfg['verify']:
        audit(x,b)
        if state.ids(x.get('last_assistant_message') or '') and state.linked_count(b):
            if hasattr(state,'refresh'):state.refresh()


def run():
    x=json.load(sys.stdin)
    event=x.get('hook_event_name')
    if event not in ('UserPromptSubmit','Stop'):return
    if event=='Stop' and (x.get('agent_id') or x.get('stop_hook_active')):return
    scoped=sys.argv[1:2]==['--hook'] and len(sys.argv)==3
    if not scoped:
        if (state.ROOT/'Database/mcp-access.json').exists() or (state.ROOT/'Database/codex.disabled').exists():return
        if getattr(sys,'frozen',False) and not (state.ROOT/'Database/full-access.enabled').is_file():return
    if event=='UserPromptSubmit':
        result=respond(x) if scoped else full_response(x,config())
        if result and 'hookSpecificOutput' in result:print(json.dumps(result,ensure_ascii=False))
        return
    # Stop is observation only. Never emit a decision, stderr feedback or instructions.
    with open(os.devnull,'w') as sink, redirect_stdout(sink),redirect_stderr(sink):
        if scoped:
            respond(x)
            return
        cfg=config()
        if cfg['mode']=='off':return
        msg=x.get('last_assistant_message') or ''
        if len(msg)>250000:return
        # File matching and database writes can exceed the host Stop timeout.
        # Use a one-shot child only for eligible bibliographies, never a chat round.
        if (sys.platform=='win32' and not getattr(sys,'frozen',False) and sys.argv[1:]!=['--finish253']
                and cfg.get('finishRefs') and re.search(r'(?im)^\s*(?:#{1,5}\s*)?(?:\*\*)?(?:参考文献|引用文献|文献来源|References|Bibliography)(?:\*\*)?[ ：:\t]*$',msg)):
            import subprocess
            b=batch(x.get('turn_id'))
            if b and ar.state(b).get('fallback') and ar.check_stop(x,b,cfg):
                packet={k:x[k] for k in ('hook_event_name','session_id','thread_id','turn_id','last_assistant_message') if k in x}
                try:
                    worker=subprocess.Popen([sys.executable,'-B','-X','utf8',str(state.ROOT/'app/hook.py'),'--finish253'],
                        creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    with worker.stdin as pipe:pipe.write(json.dumps(packet,ensure_ascii=False).encode())
                    return
                except OSError:pass
        full_response(x,cfg)

if __name__=='__main__':
    try:run()
    except Exception:
        # A locked database or malformed host event must not interrupt the user.
        sys.exit(0)
