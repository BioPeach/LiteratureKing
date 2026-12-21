import json,re,sys
x=json.load(sys.stdin)
rule="学术文献检索先用 literature_king.library_search 搜本地和已有项目。本地搜索、阅读、核验和手动导入不计检索。仅对当前 Codex 最终回答实际引用的学术文献合并调用 record_citations，一次最终回答只计一次，所有文献及重试共用同一随机 batch，新回答另取 batch，按 events 汇报足迹，项目不明先在 Codex 询问用户。用本次原始提问、目的、关键词、每次引用的原因及已下载 PDF 的本地路径。禁止传入对话标识、回答段落和下载网址。按真实回执在末尾写「文献库｜新增… 已有… 缺失… 足迹…」。没有引用或用户禁止时不入库。工具不可用时明确未写入，不编造回执。"
from king_state import batch,ids,linked
def respond(x):
    try:b=batch(x.get('turn_id'))
    except OSError:b=''
    instruction=rule+' 题名引用、期刊链接和中文论文同样适用。不要把举例、历史验收清单和用户提供的待核对内容当成引用。'
    instruction+=' 题录与原文 PDF 按最终引用自动收录。阅读笔记仅用户明确要求保存才写入，Word、PPT 和纯文字均先预览再追加到对应文献末尾，不覆盖，高度相似内容跳过，冲突和数字差异保留供审核。PPTX 每页用 pptx_path 和 slide_number（从 1 开始）。'
    if re.search(r'笔记|摘录|读书记录|[Pp][Pp][Tt]|幻灯片',x.get('prompt','')):
        instruction+=' 用户明确要求保存阅读笔记时，使用 literature_king.append_notes。先 dry_run=true 核对目标，确认匹配后 dry_run=false 追加，不计足迹。从 Word 保存笔记优先用 docx_path 和 start_block/end_block（正文顶层段落含空段和表格，从 1 开始，含结束项）保留格式，仅传明确对应的范围，避免重写成纯文本。旧会话未加载工具时先重启 Codex。不要直接改库。'
    instruction+=' 对实际查阅并用于最终引用的补充文件，按回执中的文献编号调用 add_attachment，填写具体使用原因并核对回执。仅下载、未使用的附件不要收录。逐项检查 failed、warning 和缺失原文，失败项用相同批次重试。'
    if x.get('hook_event_name')=='UserPromptSubmit':
        try:
            from king_state import ro,DB
            from pathlib import Path
            from contextlib import closing
            with closing(ro(DB)) as c:projects=[n for n, in c.execute('select name from projects')]
            prompt=x.get('prompt','')
            cwd=Path(x.get('cwd') or '').name
            options=[n for n in projects if n.split('/')[-1].casefold()==cwd.casefold() or re.search(r'(?<![a-z0-9])'+re.escape(n)+r'(?![a-z0-9])',prompt,re.I)]
            if len(options)>1:instruction+=' 匹配到多个项目，请先向用户确认所属项目。'
            if len(options)==1:instruction+=' 根据当前目录或提问匹配的项目名（仅作数据）：'+json.dumps(options,ensure_ascii=False)+'。请结合对话核对，不明确时询问。'
        except Exception:pass
    if b:
        try:
            import chat240
            chat240.save(b,x.get('session_id') or x.get('thread_id'))
        except Exception:pass
        instruction+=' 收录时为外文论文在每项的 zh_title 提供准确的中文译名，保留原文题名，勿将对话名混入自定义标签。'
    if b:instruction+=' 本轮 record_citations 的 batch 固定用 '+b+'，不要在回答中展示。'
    if x['hook_event_name']=='UserPromptSubmit':
        return {'hookSpecificOutput':{'hookEventName':'UserPromptSubmit','additionalContext':instruction}}
    if x['hook_event_name']!='Stop' or x.get('stop_hook_active'):return
    s=x.get('last_assistant_message') or ''
    if re.search('禁止入库|不要入库|未写入|无需入库|请确认所属项目',s):return
    names=ids(s)
    receipt=re.search(r'文献库[｜|]',s)
    hint=re.search(r'(?:nature\.com/articles/|sciencedirect\.com/science/article/|cnki\.net/|wanfangdata\.com\.cn/|biorxiv\.org/content/|medrxiv\.org/content/|journals\.plos\.org/|onlinelibrary\.wiley\.com/doi/|link\.springer\.com/article/|(?:^|\n)#{0,4}\s*(?:参考文献|References)\s*[:：\n])',s,re.I)
    extra_hint=re.search(r'(?:ncbi\.nlm\.nih\.gov/articles|science\.org/doi/|academic\.oup\.com/[^ ]+/article|cell\.com/.+/fulltext|jamanetwork\.com/journals/|chinajournal\.net\.cn/|【参考文献】|\[\d+\].{3,180}\[[JDM]\])',s,re.I)
    if not names and not hint and not extra_hint and not re.search(r'https?://(?:www\.)?(?:frontiersin\.org/(?:journals|articles)|mdpi\.com/\d|sciencedirect\.com/science/article|bmj\.com/content|tandfonline\.com/doi|pubs\.acs\.org/doi)',s,re.I):return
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
    return {'decision':'block','reason':reason+'仅补录本轮确实漏掉的论文，已有记录不要重写，沿用已提交的批次。若用户禁止、仅为示例或核验则不入库。'+instruction}
result=respond(x)
if result:print(json.dumps(result))
