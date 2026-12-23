from pathlib import Path
import os,sys,shutil,subprocess,tomllib,json,secrets,datetime
root=Path(sys.executable).parent
def create_catalog(c):
  c.executescript("""create table if not exists editions(published text primary key,edition integer,year integer,source text,sha text);
  create table if not exists journals(jid integer primary key,title text,serial text,impact text,subjects text);
  create table if not exists lookup(published text,token text,jid integer);
  create index if not exists idx_lookup on lookup(published,token);""")
def seed():
 import library as L
 L.init()
 import sqlite3
 with sqlite3.connect(root/'Database/journal-editions.sqlite3') as c:
  create_catalog(c)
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
 import tempfile,version_backup
 print('我是文献大王 '+version_backup.VERSION+'  |  Windows x64')
 print('升级前请退出旧软件、Codex 和 PPT 编辑器。旧版全局接入请先在旧目录用 Codex.cmd 选择 2 移除。')
 base=Path(os.environ['LOCALAPPDATA'])/'LiteratureKing'
 mode=input('1 全新安装，2 从旧安装升级，其他键退出：').strip()
 if mode not in ('1','2'):return
 old=None
 if mode=='2':
  value=input(f'旧安装目录 [{base}]：').strip().strip('"')
  old=Path(value or base).resolve()
  if not (old/'Database/library.sqlite3').is_file():raise ValueError('所选目录没有旧库，未安装')
  base=old.with_name(old.name+'-'+version_backup.VERSION)
 dest=Path(input(f'新安装目录 [{base}]：').strip().strip('"') or base)
 if any(x in str(dest) for x in '%!$&^'+chr(96)):raise ValueError('请使用不含特殊命令字符的目录')
 if not dest.is_absolute() or dest.exists() or dest.resolve().is_relative_to(root.resolve()) or (old and dest.resolve().is_relative_to(old)):
  raise ValueError('请使用旧目录和解压目录以外、尚不存在的本地 NTFS 目录')
 demo=not old and input('包含一篇示例与 PPT 笔记？[Y/n] ').strip().lower()!='n'
 dest.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory(dir=dest.parent,prefix='.lk-install-') as tmp:
  stage=Path(tmp)/'new'
  stage.mkdir()
  for name in ['我是文献大王.exe','KingTools.exe','Codex.cmd','使用说明.pdf','NOTICE.txt']:
   shutil.copy2(root/name,stage/name)
  for name in ['_runtime','Sources','tools']+(['Example'] if demo else []):shutil.copytree(root/name,stage/name)
  if old:
   print('正在备份和验证旧库，请勿修改文件。')
   snapshot=version_backup.import_install(old,stage)
  if (root/'upgrade.md').is_file():shutil.copy2(root/'upgrade.md',stage/'upgrade.md')
  subprocess.run([str(stage/'KingTools.exe'),'--finish-upgrade' if old else '--seed'],check=True)
  if dest.exists():raise FileExistsError(dest)
  stage.rename(dest)
 print('安装完成。打开 '+str(dest/'我是文献大王.exe'))
 if old:print('升级前完整快照：',dest/'Backups'/snapshot,'。旧安装保留在',old)
 if '--no-shortcut' not in sys.argv:
  import win32com.client
  sh=win32com.client.Dispatch('WScript.Shell')
  shortcut=Path(sh.SpecialFolders('Desktop'))/('我是文献大王'+(' '+version_backup.VERSION if old else '')+'.lnk')
  if not shortcut.exists():
   l=sh.CreateShortcut(str(shortcut));l.TargetPath=str(dest/'我是文献大王.exe');l.WorkingDirectory=str(dest);l.Save()
def configure():
 if not (root/'Database/answer.key').is_file():raise ValueError('请从安装后的目录运行 Codex.cmd')
 home=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')
 home.mkdir(exist_ok=True,parents=True)
 cfg=home/'config.toml';hooks=home/'hooks.json'
 print('将操作当前用户的 Codex 配置：',home)
 print('1  接入本地文献库和两条全局钩子\n2  移除本目录添加的接入\n其他键退出\n仅在最终回答引用论文时提示存入提问、目的、关键词与引用原因。所有项目均适用。历史核对须手动启动。')
 op=input('请选择：').strip()
 if op not in ['1','2']:return
 old=[p.read_bytes() if p.exists() else None for p in [cfg,hooks]]
 t=(old[0] or b'').decode('utf-8-sig').replace('\r\n','\n')
 j=json.loads((old[1] or b'{"hooks":{}}').decode('utf-8-sig'))
 v=tomllib.loads(t)
 exe=str(root/'KingTools.exe')
 if any(x in exe for x in '%!$&^'+chr(96)):raise ValueError('请使用不含特殊命令字符的安装路径')
 cmd='"'+exe+'" --hook'
 block='[mcp_servers.literature_king]\ncommand = '+json.dumps(exe,ensure_ascii=False)+'\nargs = ["--mcp"]\n'
 reg=v.get('mcp_servers',{}).get('literature_king')
 if v.get('hooks') and op=='1':raise ValueError('检测到已有内联 hooks，请先检查冲突')
 if op=='1':
  if reg is not None and block not in t:raise ValueError('已配置同名 MCP，请先检查，未覆盖')
  if reg is None:t=t.rstrip()+'\n\n'+block
 else:
  if block not in t:raise ValueError('找不到本版本原始配置，请手动检查')
  t=t.replace(block,'')
 for name in ['UserPromptSubmit','Stop']:
  groups=j.setdefault('hooks',{}).setdefault(name,[])
  entry={'hooks':[{'type':'command','command':cmd,'timeout':15}]}
  if op=='1':
   if any('kingtools.exe' in h.get('command','').lower() and h.get('command')!=cmd for g in groups for h in g.get('hooks',[])):raise ValueError('其他目录已配置文献钩子')
   if entry not in groups:groups.append(entry)
  else:
   if entry in groups:groups.remove(entry)
   if not groups:j['hooks'].pop(name)
 tomllib.loads(t)
 backup=home/('king-backup-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
 backup.mkdir()
 for p,b in zip([cfg,hooks],old):
  if b is not None:(backup/p.name).write_bytes(b)
 if [p.read_bytes() if p.exists() else None for p in [cfg,hooks]]!=old:raise ValueError('配置刚被其他应用更新，请重试')
 done=[]
 try:
  for p,b,data in zip([cfg,hooks],old,[t,json.dumps(j,ensure_ascii=False,indent=2)]):
   tmp=backup/(p.name+'.new');tmp.write_text(data,encoding='utf8',newline='\n');tmp.replace(p);done.append((p,b))
 except:
  for p,b in done:
   if b is None:p.unlink()
   else:p.write_bytes(b)
  raise
 print('配置完成。备份保存在',backup)
 if op=='1':print('重新打开 Codex，核对并信任两条命令。CLI 可用 /hooks 查看。')
def run():
 arg=sys.argv[1] if len(sys.argv)>1 else ''
 if arg=='--finish-upgrade':
  import library
  if not library.DB.is_file() or (root/'Database/app-version.txt').exists():raise ValueError('未找到待迁移的副本')
  library.init(staged=True)
 elif arg=='--install':install()
 elif arg=='--seed':seed()
 elif arg=='--config':configure()
 elif arg in ['--mcp','--hook','--audit']:
  import runpy
  for f in [sys.stdin,sys.stdout,sys.stderr]:
   if f is not None:f.reconfigure(encoding='utf8')
  runpy.run_module({'--mcp':'bridge','--hook':'hook','--audit':'king_state'}[arg],run_name='__main__')
 else:print('请从安装目录运行 Codex.cmd')
