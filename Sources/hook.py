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
    if event != 'Stop' or not ar.check_stop(payload,batch,opt) or not mcp.permitted(access,batch):
        return
    if access.get('chat') and state.linked_count(batch):
        import chat240
        chat240.save(batch,payload.get('session_id') or payload.get('thread_id'))
    if not opt["verify"]:return
    text = payload.get('last_assistant_message') or ''
    if payload.get('stop_hook_active') or re.search('禁止入库|不入库|不要归档|未授权|拒绝|未写入',text):
        return
    if state.ids(text) - state.linked(batch) or (not state.linked_count(batch) and ar.suggest(text)):
        return {'decision':'block','reason':
                '请核实是否遗漏最终回答实际引用的文献。仅补录确认遗漏的真实引用，沿用 record_citations batch='
                + batch + '。已拒绝、禁止归档、核对或举例时不写入。仅核对一次。'}


def main():
    try:
        result = respond(json.load(sys.stdin))
    except (OSError,ValueError,TypeError,AttributeError,sqlite3.Error):
        return
    if result:
        print(json.dumps(result))


import json,re,sys
from king_state import batch,ids,linked
from assist243 import config,instruction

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
    if not ar.check_stop(x,b,cfg):return
    if b and cfg.get('finishRefs'):
        try:ar.finish(x,b,cfg)
        except (ValueError,TypeError,OSError,sqlite3.Error):pass
    if x.get('stop_hook_active'):return
    # Attach the display name only once an answer event exists, even with checking off.
    if b:
        try:
            import chat240
            chat240.save(b,x.get('session_id') or x.get('thread_id'))
        except Exception:pass
    if not cfg['verify']:return
    s=x.get('last_assistant_message') or ''
    if re.search('禁止入库|不要入库|未写入|无需入库|请确认所属项目',s):return
    names=ids(s)
    receipt=re.search(r'文献库[｜|]',s)
    hint=re.search(r'(?:nature\.com/articles/|sciencedirect\.com/science/article/|cnki\.net/|wanfangdata\.com\.cn/|biorxiv\.org/content/|medrxiv\.org/content/|journals\.plos\.org/|onlinelibrary\.wiley\.com/doi/|link\.springer\.com/article/|(?:^|\n)#{0,4}\s*(?:参考文献|References)\s*[:：\n])',s,re.I)
    extra_hint=re.search(r'(?:ncbi\.nlm\.nih\.gov/articles|science\.org/doi/|academic\.oup\.com/[^ ]+/article|cell\.com/.+/fulltext|jamanetwork\.com/journals/|chinajournal\.net\.cn/|【参考文献】|\[\d+\].{3,180}\[[JDM]\])',s,re.I)
    if not names and not hint and not extra_hint and not ar.suggest(s) and not re.search(r'https?://(?:www\.)?(?:frontiersin\.org/(?:journals|articles)|mdpi\.com/\d|sciencedirect\.com/science/article|bmj\.com/content|tandfonline\.com/doi|pubs\.acs\.org/doi)',s,re.I):return
    reason='请核实最终回答是否实际引用学术论文。'
    if b:
        try:
            saved=linked(b)
            from king_state import linked_count
            count=linked_count(b)
            if names<=saved and count and receipt and not re.search('失败[：: ]*[1-9]',s):return
            if names-saved:reason+=' 本轮有 '+str(len(names-saved))+' 个标识没有匹配到足迹，先按题名、其他标识和已有回执核实。'
        except Exception:
            reason+=' 暂时无法核实数据库。'
    elif receipt:return
    return {'decision':'block','reason':reason+'仅补录本轮确实漏掉的论文，已有记录不要重写，沿用已提交的批次。若用户禁止、仅为示例或核验则不入库。'+instruction(cfg, token=b, prompt='文献')}

if __name__=='__main__':
    if sys.argv[1:2]==['--hook'] and len(sys.argv)==3:
        main()
        sys.exit()
    if (state.ROOT/'Database/mcp-access.json').exists() or (state.ROOT/'Database/codex.disabled').exists():sys.exit()
    if getattr(sys,'frozen',False) and not (state.ROOT/'Database/full-access.enabled').is_file():sys.exit()
    x=json.load(sys.stdin)
    cfg=config()
    result=full_response(x,cfg)
    if result:print(json.dumps(result,ensure_ascii=False))
    elif cfg['mode']!='off' and cfg['verify'] and x.get('hook_event_name')=='Stop' and ar.check_stop(x,batch(x.get('turn_id')),cfg) and ids(x.get('last_assistant_message') or ''):
        try:
            import king_state
            if hasattr(king_state,'refresh'):king_state.refresh()
        except OSError:pass
