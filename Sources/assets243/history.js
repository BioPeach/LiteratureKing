'use strict'
let historyOnly=false
function historyCaption(v){
 return esc(client250(v.client))+(v.chat?' · '+esc(v.chat):'')+(v.imported?' · <b class=pastLabel>历史补录</b>':'')
}
async function copyHistoryPrompt(){
 const message='请回顾当前项目以前检索过的文献，用 literature_king.import_history 补录已获准且能核实的历史最终引用。按原回答分组，保留原日期、来源、项目、对话名、提问、目的、关键词和逐篇引用理由。缺日期跳过，项目不明先问。先查库去重，补缺失题录、译名、可得原文和确实用过的附件，不写笔记。先预览，核对后提交，报告新增、已有、缺原文、足迹、关联和无法核实项。本次整理不另计。工具不可用时给我可导入的 JSON 数组，每条含 at、source、project、chat、question、purpose、keywords、confirmed 和 papers，每篇含题名 title、doi、reasons 数组。'
 try{await copy243(message);say('指令已复制，粘贴给助手即可')}
 catch(e){modal('<h2>发给助手</h2><textarea id=pastCopy rows=10 readonly></textarea>');$('#pastCopy').value=message;$('#pastCopy').select()}
}
async function openHistoryImport(){
 const template=(await api('importHistory')).template
 modal('<div id=pastImport class=panel250>'+
 '<h2>导入历史足迹</h2>'+
 '<p>每条对应一次过去的最终回答。同一篇论文可关联多次回答，重复导入只补缺失项。请跳过无法核实日期的记录。</p>'+
 '<div class="row pastActions"><input type=file hidden id=pastFile accept=".json,application/json">'+
 '<button id=pastChoose>选择 JSON 文件</button><button id=pastExample>填入空白模板</button>'+
 '<button id=pastPrompt>复制给助手的指令</button></div>'+
 '<textarea id=pastInput spellcheck=false rows=7 aria-label="历史足迹 JSON" placeholder="在此粘贴助手整理的 JSON 数组，或选择文件"></textarea>'+
 '<small>桌面导入仅处理题录和足迹，不读取文件路径。每批最多 100 条回答、500 条引用、4 MiB。</small>'+
 '<details><summary>填写要求与去重方式</summary>'+
 '<p>at 用原回答时间或日期，project 填库内项目，source 可用 codex、work、deepseek 或 unknown。chat 填对话名。问题可简写，勿粘贴整段对话。仅在核对了最终引用后将 confirmed 设为 true。</p>'+
 '<p>每篇至少填写题名、标识或 paper_id，并用 reasons 列出当时的引用理由。同一时间、项目、来源及提问按同一回答处理。同日同问但不同的回答若缺少具体时间，请另加 sequence 从 1 编号，重试沿用原编号。</p></details>'+
 '<div id=pastReview></div><div id=pastStatus role=status></div>'+
 '<div class="row pastActions"><span class=grow></span><button id=pastPreview class=primary>预览导入</button>'+
 '<button id=pastCommit class=primary hidden>确认导入</button></div></div>')
 const box=$('#pastImport'),field=$('#pastInput'),file=$('#pastFile'),list=$('#pastReview'),status=$('#pastStatus')
 const preview=$('#pastPreview'),commit=$('#pastCommit')
 let ticket='',revision=0
 function reset(){revision++;ticket='';status.textContent='';list.innerHTML='';preview.hidden=false;commit.hidden=true;field.rows=7}
 dlg.addEventListener('close',()=>{revision++;field.value='';file.value='';box.remove()},{once:true})
 field.oninput=reset
 $('#pastChoose').onclick=()=>{file.value='';file.click()}
 $('#pastPrompt').onclick=copyHistoryPrompt
 $('#pastExample').onclick=()=>{
  if(field.value.trim()&&!confirm('用空白模板替换输入框中的内容？'))return
  field.value=JSON.stringify(template,null,2);reset();field.focus()
 }
 file.onchange=async()=>{
  const src=file.files[0]
  if(!src)return
  reset()
  if(src.size>4194304){status.textContent='文件超过 4 MiB，请分批导入';return}
  const rev=revision
  try{const t=await src.text();if(revision===rev){field.value=t;reset()}}
  catch(e){status.textContent='无法读取文件，请重新选择'}
 }
 function lock(v){
  box.querySelectorAll('button,textarea').forEach(el=>el.disabled=v)
 }
 preview.onclick=async()=>{
  reset()
  const rev=revision
  try{
   if(!field.value.trim())throw Error('请先选择文件或粘贴记录')
   let records
   try{records=JSON.parse(field.value.trim())}catch(e){throw Error('JSON 格式不正确，请检查括号、逗号和引号')}
   if(!Array.isArray(records))throw Error('请提供以 [ 开头的回答数组')
   lock(true);status.textContent='正在核对题录和历史足迹…'
   const r=await api('importHistory',{records})
   if(!box.isConnected||rev!==revision)return
   ticket=r.preview_id;field.rows=3;field.scrollTop=0
   list.innerHTML='<h3>核对 '+r.answers+' 条回答</h3><div id=pastItems>'+r.items.map(e=>
    '<details><summary><small>'+esc(e.at.replace('T',' '))+' · '+esc(e.project)+' · '+esc(client250(e.source))+(e.chat?' · '+esc(e.chat):'')+'</small>'+
    '<div><b class=pastLabel>'+(e.new?'新增足迹':'合入已有足迹')+'</b> '+esc(e.question)+' · '+e.papers.length+' 篇</div></summary>'+
    e.papers.map(p=>'<p><b>'+(p.new?'新题录':p.linked?'已在库':'已关联')+'</b>　'+esc(p.title)+'<br><small>'+esc(p.reasons.join('；'))+'</small></p>').join('')+'</details>').join('')+'</div>'
   status.textContent='预计新增 '+r.new+' 篇，已有 '+r.existing+' 篇，缺原文 '+r.missing+' 篇。新增足迹 '+r.events+' 条、关联 '+r.links+' 条。尚未写入。'
   preview.hidden=true;commit.hidden=false
   commit.scrollIntoView({block:'nearest'})
  }catch(e){status.textContent=e.message}finally{lock(false)}
 }
 commit.onclick=async()=>{
  if(!ticket)return
  lock(true)
  const preview_id=ticket;ticket=''
  try{
   const r=await api('importHistory',{preview_id})
   if(box.isConnected)dlg.close()
   historyOnly=false;historyFilter='';offset=0
   if(scope==='足迹')await listing()
   say('导入完成 · 新增 '+r.new+' 篇 · 已有 '+r.existing+' 篇 · 缺原文 '+r.missing+' 篇 · 新增足迹 '+r.events+' 条 · 新增关联 '+r.links+' 条')
  }catch(e){reset();status.textContent=e.message}finally{lock(false)}
 }
}
