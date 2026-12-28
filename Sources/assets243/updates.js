'use strict'
function backSettings251(){
 // Let the current panel discard previews and clear sensitive fields before reopening.
 dlg.addEventListener('close',settings251,{once:true})
 dlg.close()
}
function settings251(){
 const panels=[
  ['外观与主题色','主题色、深浅模式、字号与阅读清晰度',themeSettings,'M12 3a9 9 0 1 0 0 18c2 0 2-1.5 1-3s0-3 2-3h2a5 5 0 0 0 5-5c0-4-5-7-10-7ZM7 11h.3M11 7h.3M16 8h.3'],
  ['AI 助手与用量','接入来源、访问权限与每轮提示',assistant243,'M4 5h16v12H9l-5 4V5Zm4 4h8m-8 4h5'],
  ['原文与机构访问','本轮文件复用、图书馆登录与账号',access253,'M3 9h18L12 3 3 9Zm2 3v6m5-6v6m4-6v6m5-6v6M3 21h18'],
  ['期刊分区与影响因子','JCR 年度表、文件导入与每月检查',annualForm,'M4 4h16v16H4ZM4 9h16M10 9v11M4 14h16'],
  ['软件与钩子更新','检查新版本，选择是否自动升级',updates251,'M20 10a8 8 0 0 0-14-4L3 9m0-5v5h5m-4 5a8 8 0 0 0 14 4l3-3m0 5v-5h-5'],
  ['插件中心','安装插件、管理项目授权',plugins250,'M8 3v5m8-5v5M5 8h14v3a7 7 0 0 1-14 0V8Zm7 10v3'],
  ['WebDAV 同步','设置服务器，在多台设备间同步文献库',davPanel,'M6 17a4 4 0 0 1-1-8 7 7 0 0 1 14 1 4 4 0 0 1-1 7M9 14l3-3 3 3m-3-3v10']
 ].filter(([, ,open])=>!macOS||![updates251,annualForm,access253].includes(open))
 modal('<div id=hub251><h2>设置</h2>'+panels.map(([name,tip,,path])=>
  '<button type=button><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75"><path d="'+path+'"/></svg><span class=grow><b>'+name+'</b><small>'+tip+'</small></span><span aria-hidden=true>›</span></button>').join('')+'</div>')
 dlg.querySelectorAll('#hub251 button').forEach((b,i)=>b.onclick=panels[i][2])
}
const updater251=(op='status',data={})=>api('updates251',{op,...data})
async function updates251(){
 const initial=await updater251()
 function option(key,title,tip){
  const id=key==='check'?'autoCheck251':key+'251'
  return '<label class=option243><input id="'+id+'" type=checkbox '+(initial[key]?'checked':'')+'><span>'+title+'<small>'+tip+'</small></span></label>'
 }
 modal('<form id=updateForm251 class=tools243><h2>软件与钩子更新</h2><b>Windows · 当前版本 '+esc(initial.version)+'</b>'+
 '<small>仅检查 GitHub 上 BioPeach / LiteratureKing 的正式版。不会发送文献、笔记或对话。</small>'+
 '<p class=plugin250 id=updateState251 role=status></p><div class=btns><button type=button id=check251>立即检查</button><button type=button id=download251 hidden>下载新版</button><button type=button id=install251 hidden>安装并重启</button></div><hr>'+
 option('check','自动检查新版本','打开软件时检查，之后每天最多自动检查一次。')+
 option('autoInstall','自动下载并安装软件更新','下载并核对校验值。选择左侧的「退出应用」时，先备份文献库再更新。不会中途关掉阅读器。')+
 option('autoHook','钩子跟随软件更新','开启后使用当前软件附带的 Codex / Work 钩子。关闭时，软件升级保留原有钩子和提示规则。不会修改助手授权。')+
 '<small id=hookState251></small><hr><div class=row><span class=grow></span>'+btn('取消','dlg.close()')+'<button class=primary id=save251>保存设置</button></div></form>')
 const form=$('#updateForm251'),check=$('#check251'),download=$('#download251'),install=$('#install251')
 const auto=$('#autoInstall251'),daily=$('#autoCheck251'),hook=$('#autoHook251')
 function values(){return {check:daily.checked,autoInstall:auto.checked,autoHook:hook.checked}}
 function paint(v){
  if(!form.isConnected)return
  $('#hookState251').textContent='当前钩子版本 '+v.hookVersion+' · 检查更新不占用每轮对话提示。'
  $('#updateState251').textContent=[v.message||'还没有检查过更新',v.lastCheck?'上次检查 '+v.lastCheck:'',v.lastInstall||''].filter(Boolean).join('　')
  check.disabled=v.busy;check.textContent=v.busy?'处理中…':'立即检查'
  download.hidden=!v.available||v.ready||v.busy
  install.hidden=!v.ready||v.busy
  if(v.busy)setTimeout(async()=>{if(form.isConnected&&dlg.open)paint(await updater251())},1100)
 }
 daily.onchange=()=>{if(!daily.checked)auto.checked=false}
 auto.onchange=()=>{if(auto.checked)daily.checked=true}
 form.onsubmit=async e=>{
  e.preventDefault()
  await updater251('save',values())
  dlg.close();say('已保存更新设置')
 }
 check.onclick=async()=>{check.disabled=true;try{paint(await updater251('check'))}catch(e){check.disabled=false;throw e}}
 download.onclick=async()=>paint(await updater251('download'))
 install.onclick=async()=>{
  if(!confirm('立即备份文献库，安装已校验的新版本并重启？请先关闭正在使用文献库的其他助手。'))return
  await pending
  await updater251('save',values())
  await updater251('install')
  document.body.textContent='正在备份和更新。完成后将重新打开应用。'
 }
 paint(initial)
}
async function watchUpdates251(){
 try{
  const v=await updater251()
  if(v.busy)return setTimeout(watchUpdates251,4000)
  if(v.available||v.lastInstall?.includes('失败'))say((v.lastInstall?.includes('失败')?v.lastInstall:v.message)+' · 设置 → 软件与钩子更新')
 }catch{}
}
