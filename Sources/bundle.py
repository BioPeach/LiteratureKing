from pathlib import Path
import os,sys,shutil,subprocess,tomllib,json,secrets,datetime
root=Path(sys.executable).parent
def seed():
 import library as L
 L.init()
 import sqlite3
 with sqlite3.connect(root/'Database/journal-editions.sqlite3') as c:
  c.executescript("""create table editions(published text primary key,edition integer,year integer,source text,sha text);
  create table journals(jid integer primary key,title text,serial text,impact text,subjects text);
  create table lookup(published text,token text,jid integer);
  create index idx_lookup on lookup(published,token);""")
 with L.db() as c:
  if c.execute('select count(*) from papers').fetchone()[0]:raise RuntimeError('已有资料，停止导入')
 with (root/'Database/answer.key').open('xb') as f:f.write(secrets.token_bytes(32))
 p=root/'Example'
 if not p.exists():return
 import pymupdf
 raw=(p/'article.pdf').read_bytes()
 i=L.put(dict(title='Ten Simple Rules for Writing a Literature Review',authors='Marco Pautasso',journal='PLOS Computational Biology',year='2013',doi='10.1371/journal.pcbi.1003149',tags='文献综述, 阅读方法',extra={'volume':'9','issue':'7','pages':'e1003149','个人标签':'示例, 精读'},manual_reason='软件示例，练习摘录、批注与幻灯片笔记'),'示例项目/综述写作',raw)['id']
 with pymupdf.open(stream=raw,filetype='pdf') as d:
  page=d[0];b=page.search_for('Ten Simple Rules')[0]
  rect=[[100*b.x0/page.rect.width,100*b.y0/page.rect.height,100*b.width/page.rect.width,100*b.height/page.rect.height]]
 sid=secrets.token_hex(16)
 for ext in ['.pptx','.png']:shutil.copyfile(p/('note'+ext),root/'Attachments'/(sid+ext))
 with L.db() as c:
  c.execute('insert into slides values(?,?)',(sid,i))
  c.execute('insert into marks(pid,page,rect,color,comment) values(?,?,?,?,?)',(i,1,L.enc(rect),0,'阅读目标：把综述写作建议转化为下一次检索的行动清单。'))
  c.execute('update papers set note=? where id=?',('示例笔记｜写综述时怎么留下可追溯的证据？\n\n第 1 页 · 先限定问题和读者。每轮检索都写下关键词、日期和取舍理由。\n\n我的做法：每篇记下核心结论、证据和局限，再按问题比较不同论文。\n\n练习：在原文选中一句话，点“摘录”。下方的单页幻灯片也可双击编辑。',i))
 L.index(i)
 import suite240
 suite240.index_extras()
 with L.db() as c:c.execute("update papers set zh_title='撰写文献综述的十条简单规则',zh_source='示例译名' where id=?",(i,))
def install():
 print('我是文献大王 2.4.2  |  Windows x64\n请使用新的本地 NTFS 目录。已有目录不会被覆盖。')
 dest=Path(os.environ['LOCALAPPDATA'])/'LiteratureKing'
 s=input(f'安装到 [{dest}]，直接回车或输入新目录：').strip().strip('"')
 if s:dest=Path(s)
 demo=input('包含一篇示例与 PPT 笔记？[Y/n] ').strip().lower()!='n'
 if any(x in str(dest) for x in '%!$&^'+chr(96)):raise ValueError('请使用不含特殊命令字符的目录')
 if not dest.is_absolute() or dest.exists() or dest.resolve().is_relative_to(root.resolve()):raise ValueError('请选择尚不存在的绝对路径')
 dest.mkdir(parents=True)
 for name in ['我是文献大王.exe','KingTools.exe','Codex.cmd','使用说明.pdf','NOTICE.txt']:
  shutil.copy2(root/name,dest/name)
 for name in ['_runtime','Sources','tools']+(['Example'] if demo else []):shutil.copytree(root/name,dest/name)
 subprocess.run([str(dest/'KingTools.exe'),'--seed'],check=True)
 if '--no-shortcut' not in sys.argv:
  import win32com.client
  sh=win32com.client.Dispatch('WScript.Shell')
  shortcut=Path(sh.SpecialFolders('Desktop'))/'我是文献大王.lnk'
  if not shortcut.exists():
   l=sh.CreateShortcut(str(shortcut));l.TargetPath=str(dest/'我是文献大王.exe');l.WorkingDirectory=str(dest);l.Save()
 print('安装完成。打开 '+str(dest/'我是文献大王.exe')+'\n可选：退出 Codex 后，打开安装目录内 Codex.cmd。')
def configure():
 import private_mcp
 access=root/'Database/mcp-access.json'
 if not (root/'Database/answer.key').is_file():raise ValueError('请从安装后的目录运行 Codex.cmd')
 print('1 项目检索，2 撤销本机授权，3 项目检索及 AI 自动归档，其他键退出。不会安装全局钩子。')
 op=input('请选择：').strip()
 if op=='2':
  access.unlink(missing_ok=True)
  print('已撤销。请同时移除之前手动添加的项目 MCP 配置并重启 Codex。')
  return
 if op not in ('1','3'):return
 with private_mcp.connect() as c:
  names=[n for n, in c.execute('select name from projects order by name')]
 for i,n in enumerate(names,1):print(i,n)
 if not names:raise ValueError('请先在文献库内创建项目')
 choice=int(input('输入授权项目编号（更换授权前请移除旧工作区的 MCP 配置）：'))
 if not 1<=choice<=len(names):raise ValueError('无效项目')
 data=dict(project=names[choice-1],pages=input('允许将指定单页 PDF 正文返回模型？[y/N] ').lower()=='y',
           record=op=='1' and input('允许为库中已存在的文献记录引用次数？[y/N] ').lower()=='y')
 if op=='3':
  print('仅在授权工作区按最终回答引用归档题录和简短理由，默认不联网，不保存提问和会话名。')
  data.update(auto=True,online=input('允许发送论文标识以补题录、获取开放 PDF？[y/N] ').lower()=='y',
              context=input('允许额外保存原始提问、目的和关键词？[y/N] ').lower()=='y',
              chat=input('允许从本机索引关联有引用的会话名？[y/N] ').lower()=='y')
 data['binding']=secrets.token_hex(16)
 tmp=access.with_suffix('.'+data['binding']+'.tmp')
 tmp.write_text(json.dumps(data,ensure_ascii=False),'utf8')
 tmp.replace(access)
 print('仅在受信任的本地工作区 .codex/config.toml 添加以下内容，不要提交此配置。重新授权后旧配置失效。')
 print('[mcp_servers.literature_king]')
 print('command = '+json.dumps(sys.executable if sys.platform=='darwin' else str(root/'KingTools.exe'),ensure_ascii=False))
 print('args = ["--mcp", "'+data['binding']+'"]')
 print('default_tools_approval_mode = "prompt"')
 if data.get('auto'):
  import shlex
  exe=sys.executable if sys.platform=='darwin' else str(root/'KingTools.exe')
  command=('"'+exe+'"' if sys.platform=='win32' else shlex.quote(exe))+' --hook '+data['binding']
  for event in ('UserPromptSubmit','Stop'):
   print('[[hooks.'+event+']]')
   print('hooks = [{type="command", command='+json.dumps(command,ensure_ascii=False)+', timeout=15}]')
def run():
 arg=sys.argv[1] if len(sys.argv)>1 else ''
 if arg=='--install':install()
 elif arg=='--seed':seed()
 elif arg=='--config':configure()
 elif arg in ['--mcp','--hook','--audit']:
  import runpy
  for f in [sys.stdin,sys.stdout,sys.stderr]:
   if f is not None:f.reconfigure(encoding='utf8')
  runpy.run_module({'--mcp':'bridge','--hook':'hook','--audit':'king_state'}[arg],run_name='__main__')
 else:print('请从安装目录运行 Codex.cmd')
