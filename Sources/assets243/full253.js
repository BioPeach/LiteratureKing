'use strict'
function panel253(d,inReader){
 const v=d.full253
 if(!v||d.trash)return ''
 const known=!!d.file
 const caption=known?[v.label,v.source,v.at?.slice(0,10)].filter(Boolean).join(' · '):v.reason
 return '<details class="source253" '+(!known?'open':'')+'><summary>原文归档 · '+esc(known?v.label:'缺失原因')+'</summary>'+
 '<p>'+esc(caption)+'</p>'+(v.at&&!known?'<small>上次核查 '+esc(v.at.replace('T',' '))+'</small>':'')+
 (/^(xml|html|draft)$/.test(v.kind)?'<p>正文重排，页码与出版版不同。核对图表、公式时请查出版版。</p>':'')+
 (!known&&v.pmcid&&!inReader?'<p>PMC · '+esc(v.pmcid)+'　可核对网页全文</p><div class=btns>'+btn('打开 PMC','openPmc253('+d.id+')')+btn('导入网页正文','pastePmc253('+d.id+')')+'</div>':'')+
 (inReader?'<small>请返回文献列表更换原文。</small>':'<div class=btns>'+btn(known?'检查更高版本':'查找开放原文','fetch253(this,'+d.id+')')+btn(known?'核对本地版本':'选择本地原文','file253('+d.id+')')+btn('机构访问','login253('+d.id+')')+'</div>')+'</details>'
}
async function access253(){
 const v=await api('full253',{op:'prefs'})
 modal('<form class=tools243 id=access253><h2>原文与机构访问</h2>'+
 '<label class=row><input type=checkbox name=discover '+(v.discover?'checked':'')+'>优先复用本轮工作目录的原文</label>'+
 '<small>全库授权时，仅在最终引用归档时查找本轮新增或改动的 PDF、HTML、XML，核对题名与 DOI。关闭后仍支持明确指定的本地文件。</small>'+
 '<h3>图书馆或单位登录</h3><label>机构名称<input name=institution maxlength=120 placeholder="学校或研究所" value="'+esc(v.institution)+'"></label>'+
 '<label>登录入口<input type=url name=url maxlength=512 placeholder="https://library.example.edu/" value="'+esc(v.url)+'"></label>'+
 '<small>填写官方 HTTPS 登录页。图书馆提供代理时，可使用 https://proxy.example.edu/login?url={url} 转到论文。请勿填写带会话令牌的地址。</small>'+
 '<label>登录 ID（可选）<input name=account autocomplete=off maxlength=120 value="'+esc(v.account)+'"></label>'+
 '<small>机构和 ID 仅保存在本机，使用 Windows 当前账户加密，不进文献库或 WebDAV。密码、验证码在机构官网输入，可由浏览器管理。</small>'+
 '<p>在文献详情点「机构访问」，登录下载后用「选择本地原文」归档。软件不会读取浏览器里的密码或登录状态。</p>'+
 '<div class=btns><button class=primary type=submit>保存</button>'+btn('清除本机配置','clear253()')+'</div></form>')
 const f=dlg.querySelector('#access253')
 f.onsubmit=async e=>{
  e.preventDefault()
  try{await api('full253',{op:'save',...Object.fromEntries(new FormData(f)),discover:f.elements.discover.checked});dlg.close();say('原文设置已保存')}catch(e){say(e.message)}
 }
}
async function clear253(){
 if(!confirm('清除机构入口和账号，并恢复默认原文设置？'))return
 await api('full253',{op:'save',reset:true});dlg.close();say('已恢复默认设置')
}
async function login253(id){
 const v=await api('full253',{op:'prefs'})
 if(!v.url)return access253()
 modal('<h2>'+esc(v.institution||'机构访问')+'</h2><p>'+esc(v.url)+'</p>'+
 (v.account?'<p>登录 ID　'+esc(v.account)+' '+btn('复制 ID','copy253()')+'</p>':'')+
 '<p>请核对域名，在学校或图书馆的网页输入密码。下载后，回到这里选择已保存的原文。</p><div class=btns>'+btn('打开机构登录页','open253('+id+')','primary')+btn('选择已下载原文','file253('+id+')')+btn('更改设置','access253()')+'</div>')
}
async function open253(id){
 try{if(!await api('full253',{op:'login',id}))say('浏览器未能打开，请检查机构入口')}catch(e){say(e.message)}
}
async function copy253(){
 await navigator.clipboard.writeText((await api('full253',{op:'prefs'})).account);say('已复制登录 ID')
}
function file253(id){
 if(current?.id!==id||reading)return
 modal('<h2>选择本地原文</h2><p>'+esc(current.title)+'</p><p>支持 PDF、HTML 和 XML。请仅选择有权保存的完整正文。系统会核对标识，拒绝不一致的文件。</p>'+
 '<input id=local253 type=file accept=".pdf,.html,.htm,.xml,.nxml">'+
 '<p><label><input type=checkbox id=vor253> 已核实此 PDF 为出版社正式出版版</label></p>'+
 (current.full253?.pmcid?'<p>老论文首页没有 DOI 时，请先在 PMC 核对原版。确认后仍会检查题名、首位作者和年份。</p>':'')+
 '<small>同级或较低版本不覆盖。替换会重新索引，旧文件仅存于本地恢复备份。有页内批注时停止替换。</small><div class=btns>'+btn('核对并归档','fetch253(this,'+id+',true)','primary')+'</div>')
}
async function openPmc253(id){
 try{if(!await api('full253',{op:'pmc',id}))say('未能打开默认浏览器')}catch(e){say(e.message)}
}
function pastePmc253(id){
 if(current?.id!==id||reading)return
 modal('<h2>导入 PMC 网页正文</h2><p>'+esc(current.title)+'</p><p>'+esc(current.full253.pmcid)+'　'+btn('打开 PMC','openPmc253('+id+')')+'</p>'+
 '<p>在原文页面按 Ctrl+A、Ctrl+C，回到这里粘贴。请包含题名、DOI、PMCID、正文和参考文献。只导入有权保存的全文。</p>'+
 '<textarea id=pmcText253 rows=8 style="width:100%;box-sizing:border-box" spellcheck=false placeholder="按 Ctrl+V 粘贴一篇完整文章"></textarea>'+
 '<p>文字会在本机重排为可检索 PDF。图片、公式、表格和页码可能无法还原。若网页只有摘要，请下载原版 PDF 后选择本地原文。</p>'+
 '<div role=alert id=pmcError253></div><div class=btns>'+btn('选择本地原文','file253('+id+')')+btn('核对并归档','archivePmc253(this,'+id+')','primary')+'</div>')
 $('#pmcText253').focus()
}
function archivePmc253(button,id){
 const file=new File([$('#pmcText253').value.trim()],'PMC.txt',{type:'text/plain'})
 if(!file.size||file.size>4194304){$('#pmcError253').textContent='请粘贴一篇不超过 4 MiB 的完整文章';return}
 $('#pmcError253').textContent=''
 return fetch253(button,id,true,file)
}
async function fetch253(button,id,local=false,pasted=null){
 if(reading||current?.id!==id)return
 const file=local?(pasted||$('#local253').files[0]):null
 if(local&&!file)return say('请先选择原文文件')
 if(file?.size>100*1024*1024)return say('文件超过 100 MiB')
 if(current.file&&!confirm('核对后仅以更高等级的版本替换现有原文，是否继续？'))return
 const initial=button.textContent
 button.disabled=true;button.textContent='正在核验…'
 try{
  await pending
  const out=local?await api('fullFile253',{op:'local',id,name:file.name,published:!!$('#vor253')?.checked},file):await api('full253',{op:'fetch',id})
  if(local&&button.isConnected)dlg.close()
  if(!reading&&current?.id===id)await listing(id)
  say(out.message)
 }catch(e){if(pasted&&$('#pmcError253'))$('#pmcError253').textContent=e.message;else say(e.message)}finally{button.disabled=false;button.textContent=initial}
}
