"""Shared, per-install settings. No prompts, session ids or credentials in this file."""
import json, re, sys, uuid
from pathlib import Path

from library import ROOT
PREFS = ROOT / 'Database' / 'assistant.json'
DEFAULT = dict(mode='always', verify=True, project=True, noteHints=True, concise=False, harness=False, codex=True, work=False, fallbackWork=False, dshAuto=False, finishRefs=False)
MODES = ('always', 'related', 'off')
RULE = ('学术检索先用 literature_king.library_search。仅最终实际引用的论文（含中文、题名及链接）合并 record_citations；'
        '禁录、示例、核验、本地查阅及手动导入不计。项目不明先问。按工具说明存译名、PDF及已用附件，'
        '核对回执，末尾报「文献库｜新增… 已有… 缺失… 足迹(events)…」，不可用注明未写入。'
        '笔记仅受托时预览后追加。')
NOTES = re.compile(r'笔记|摘录|读书记录|ppt|幻灯片|docx|notes?\b|批注', re.I)
RELATED = re.compile(r'论文|文献|研究|综述|调研|引[用文]|题录|文章|期刊|检索|参考|摘要|出处|原文|补充材料|来源|资料|入库|收录|足迹|附件|'
                     r'pubmed|pmcid|arxiv|bioRxiv|doi|pmid|pdf|paper|article|journal|citat|referenc|research|litera|10\.\d{4,9}/', re.I)

def config(values=None):
    if values is None:
        try:
            data = json.loads(PREFS.read_text('utf8'))
            return validate(data)
        except (OSError, ValueError, TypeError):
            return DEFAULT.copy()
    data = validate(values)
    if data['harness'] and (ROOT/'Database/mcp-access.json').exists():raise ValueError('已绑定项目，不能同时授权全库')
    tmp = PREFS.with_suffix('.' + uuid.uuid4().hex + '.tmp')
    tmp.write_text(json.dumps(data), 'utf8')
    tmp.replace(PREFS)
    return data

def validate(v):
    if isinstance(v,dict):v=dict(codex=True,work=False,fallbackWork=False,dshAuto=False,finishRefs=False)|v
    if not isinstance(v, dict) or v.get('mode') not in MODES or any(type(v.get(k)) is not bool for k in DEFAULT if k!='mode'):
        raise ValueError('助手设置格式无效')
    return {k:v[k] for k in DEFAULT}

def history_request(prompt):
    # Publication date filters ("过去五年发表的论文") are ordinary searches.
    return bool(re.search(r'补录|导入|入库|录入|归档|收录|补回|import|backfill',prompt,re.I)
                and re.search(r'历史(?:检索|记录|足迹|对话|文献|最终回答|回答|引用)|(?:补录|导入).{0,8}足迹|'
                              r'(?:回忆|回顾|回溯|之前|以前|以往|往期|上次|昨日|昨天|过往|过去|旧|此前|最近).{0,16}'
                              r'(?:检索过|检索的|检索记录|检的记录|检索并引用|查过|查到|查阅过|引用过|引用的|查的|提问|回答|搜过|对话|足迹|会话|已引用)|'
                              r'(?:historical|previous|past).{0,20}(?:citations?|answers?|conversations?)|import_history',prompt,re.I)
                and not re.search(r'新增检索|重新检索|同时检索|再检索|另外检索|另查|再查找|再搜|开发|导入功能|怎么用',prompt))

def history_hint(token):
    return ('先查 literature_king.library_search。历史补录用 import_history，无参数取格式。仅按已核实的原最终回答归档，项目不明先问。预览、提交并报回执，勿另记本轮。'
            +('保密 batch='+token if token else ''))

def instruction(cfg, prompt='', token='', hint=''):
    if cfg['mode']=='off': return ''
    if history_request(prompt):return history_hint(token)+hint
    if cfg['mode']=='related' and not (RELATED.search(prompt) or NOTES.search(prompt) or hint): return ''
    s = RULE + ('本轮及重试共用保密 batch='+token if token else '每次回答新建随机 batch，重试复用。')
    if cfg['noteHints'] and NOTES.search(prompt):
        s += ' 用 append_notes，先 dry_run=true 核对，后 false；Word 保留格式，PPT 逐页，跳过高度相似，保留数值冲突审核，勿直接改库。'
    return s + hint

def harness():
    exe = ROOT/'KingTools.exe'
    if sys.platform=='darwin':
        command,args=sys.executable,['--mcp','--dsh']
    elif exe.is_file():
        command, args = str(exe), ['--mcp','--dsh']
    else:
        command, args = str(ROOT/'.venv/Scripts/python.exe'), ['-X','utf8',str(ROOT/'app/bridge.py'),'--dsh']
    entry = dict(serverName='literature_king', transport='stdio', command=command, args=args, toolCallTimeoutMs=300000)
    yaml = "- id: mcp-literature-king\n  name: '@deepseek-ai/dsh-mcp-client'\n  config:\n"
    yaml += ''.join('    '+k+': '+json.dumps(v,ensure_ascii=False)+'\n' for k,v in entry.items())
    return dict(scoped=(ROOT/'Database/mcp-access.json').exists(),command=command,args=args,yaml=yaml, rule=RULE+' 每次回答生成独立随机 batch，重试复用。')

def settings(x):
    p = config(x.get('values'))
    return dict(prefs=p, defaults=DEFAULT, harness=harness(), chars=len(instruction(p, token='0'*32)))
