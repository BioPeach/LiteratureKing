"""Project-only Codex hooks. Never archive an answer just because it contains a DOI."""
import json
import re
import sqlite3
import sys

import king_state as state
import private_mcp as mcp


def respond(payload):
    access = mcp.grant('--hook')
    if access.get('auto') is not True or payload.get('agent_id'):
        return
    batch = state.batch(payload.get('turn_id'))
    if not batch:
        return
    event = payload.get('hook_event_name')
    if event == 'UserPromptSubmit':
        prompt = payload.get('prompt') or ''
        if re.search(r'(?:不(?:要|用|必|需)?|禁止|别|勿)\s*(?:自动)?\s*(?:归档|入库|记录引用|收录)|(?:do not|don\'t|never) archive|no archiving', prompt, re.I):
            return
        mcp.allow_turn(access, batch)
        context = (
            '学术检索先查 literature_king.library_search。仅当最终回答确实引用论文且用户允许时，'
            '合并调用 literature_king.record_citations，传 papers 数组和本轮 batch=' + batch +
            '。每篇给出题名或 DOI、PMID、PMCID、arXiv 编号以及 reasons 引用理由列表，可附中文译名。'
            '只保存与文献相关的简短理由，不写隐私、对话内容、文件路径或网址。'
            '举例、用户提供的核对清单和单纯阅读不入库。按真实回执说明新增、已有、缺失和失败数量，'
            '失败重试沿用同一 batch，不要向用户展示 batch。用户禁止或拒绝工具调用时停止。'
        )
        if access.get('context'):
            context += '已授权保存原始提问，调用时可填写 question、purpose、keywords。'
        return {'hookSpecificOutput':dict(hookEventName=event, additionalContext=context)}
    if event != 'Stop' or not mcp.permitted(access,batch):
        return
    if access.get('chat') and state.linked_count(batch):
        import chat240
        chat240.save(batch,payload.get('session_id') or payload.get('thread_id'))
    text = payload.get('last_assistant_message') or ''
    if payload.get('stop_hook_active') or re.search('禁止入库|不入库|不要归档|未授权|拒绝|未写入',text):
        return
    if state.ids(text) - state.linked(batch):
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


if __name__ == '__main__':
    main()
