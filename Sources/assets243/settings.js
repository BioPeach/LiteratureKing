'use strict';
async function assistant243(){
 const {prefs,defaults,harness:h}=await api('assistant243')
 let auth=await api('access243',{op:'status'})
 const row=(key,name,tip)=>'<label class=option243><input type=checkbox id='+key+'><span>'+name+'<small>'+tip+'</small></span></label>'
 modal('<div id=ai243 class=tools243><h2>AI 助手与用量</h2><section id=auth243></section><hr><section id=clients250></section><hr><label>每轮提示<select id=mode243><option value=always>精简全功能 · 每轮提示（推荐）</option><option value=related>按需提示 · 仅匹配文献线索或项目时</option><option value=off>暂停提示与漏录检查 · 保留手动工具</option></select></label><p id=modeHint class=muted></p>'+row('verify','回答结束时静默核对','只在本机记录核对数量，不打断对话，不追加消息。未匹配标识不等于漏录篇数。')+row('project','提示候选项目','根据目录或问题匹配。关闭后仍可手动指定项目。')+row('noteHints','笔记操作提示','只在涉及笔记、Word 或幻灯片时追加。关闭不影响编辑器。')+row('concise','精简 MCP 查询返回','减少列表字段，读取单篇时隐藏笔记和足迹等。用 full=true 随时取回完整内容。')+'<div class=row><button id=aiReset>恢复默认</button><span class=grow></span><button id=aiSave class=primary>保存设置</button></div><hr><details id=dsh243><summary>接入 DeepSeek Harness</summary>'+row('harness','允许 Harness 全库接入','仅在可信设备使用。可读取笔记、全文和附件，写入足迹。保存后重启连接。与单项目授权互斥。')+'<p>在 Harness 的 MCP 设置中添加本地 stdio 服务，名称填 literature_king，超时建议 300 秒。下方是此安装目录的启动命令与参数。也可复制 Cordis 配置到对应 Agent 作用域，两种方式选其一。</p><label>命令<input readonly id=dshCmd></label><label>参数（逐项）<textarea readonly id=dshArgs rows=3></textarea></label><div class=btns><button id=copyDsh>复制 Cordis YAML</button><button id=copyRule>复制归档规则</button></div><small>支持本地检索、阅读、最终引用入库、已用附件和笔记。Harness 通过 MCP 接收规则，建议同时添加到项目指令。可在上方生成自动归档伴随插件配置，仍须加载官方 MCP 客户端。</small></details></div>')
 clients250(auth,h)
 const authPanel=$('#auth243')
 function renderAuth(){
  authPanel.innerHTML='<div class="row"><b>Codex 访问范围</b><span class=grow></span><small id=currentAuth></small></div><label><select id=scope243 aria-label="Codex 访问范围">'+(auth.windows?'<option value=full>个人全库</option>':'')+'<option value=project>仅限单项目</option><option value=off>关闭 Codex 接入</option></select></label><small id=scopeHint></small><div id=projectChoices><label>允许访问的科研项目<select id=scopeProject></select></label>'+row('scopePages','允许读取指定 PDF 页','只返回所选项目的指定页文字。')+row('scopeAuto','自动归档最终引用','允许新增题录和简短理由。下列额外权限默认关闭。')+'<div id=scopeMore>'+row('scopeOnline','联网补全题录和原文','会发送论文标识。')+row('scopeContext','保存原始提问、目的和关键词','仅用于已引用文献的检索足迹。')+row('scopeChat','关联对话名称','从本机索引读取名称，作为项目下的标签。')+'</div><div id=scopeRecordOption>'+row('scopeRecord','允许显式记录已有文献的引用','只作用于所选项目内已有的题录。')+'</div></div><div class=btns><button id=applyScope>应用访问范围</button><button id=copyScope>复制项目配置</button></div><small id=scopeResult role=status></small>'
  const mode=$('#scope243'),project=$('#scopeProject'),apply=$('#applyScope'),copy=$('#copyScope')
  $('#currentAuth').textContent='当前 · '+({full:'个人全库',project:auth.project,off:'未启用'})[auth.mode]
  mode.value=auth.mode
  for(let name of auth.projects)project.add(new Option(name,name))
  if(auth.project)project.value=auth.project
  const fields={pages:'scopePages',auto:'scopeAuto',online:'scopeOnline',context:'scopeContext',chat:'scopeChat',record:'scopeRecord'}
  for(let [k,id] of Object.entries(fields))$('#'+id).checked=auth.flags[k]
  const flags=()=>Object.fromEntries(Object.entries(fields).map(([k,id])=>[k,$('#'+id).checked]))
  function updateScope(){
   const scoped=mode.value==='project',auto=$('#scopeAuto').checked
   $('#scopeHint').textContent=({full:'允许全库检索、读取笔记与附件、按最终引用归档，会记录提问与对话名。仅用于可信个人环境。',off:'撤销当前 Codex 权限。不会删除文献，也不会更改独立的 Harness 设置。',project:'仅返回所选项目的题录。应用后请复制项目配置至受信任工作区的 .codex/config.toml，勿提交到 Git。'})[mode.value]
   $('#projectChoices').hidden=!scoped
   $('#scopeMore').hidden=!auto;$('#scopeRecordOption').hidden=auto
   const changed=mode.value!==auth.mode || (scoped&&(project.value!==auth.project||Object.entries(flags()).some(([k,v])=>v!==auth.flags[k])))
   apply.disabled=!changed||(scoped&&!project.value)
   copy.hidden=changed||auth.mode!=='project'
   $('#scopeResult').textContent=scoped&&!project.value?'请先创建或选择一个科研项目。':''
  }
  authPanel.onchange=updateScope;updateScope()
  apply.onclick=async()=>{
   const requested=mode.value
   const message=({project:'只授权「'+project.value+'」。若有全库接入将先备份并移除，原项目配置也会失效。',full:'确认允许访问全部文献、附件、笔记和足迹？将备份并更新当前用户的 Codex 全局配置和两条钩子。',off:'确认撤销 Codex 访问权限？如有本应用的全局接入将备份并移除。'})[requested]
   if(!confirm(message+'\n请先结束正在录入的会话。切换后重启 Codex。'))return
   apply.disabled=true
   try{
    auth=await api('access243',{op:'apply',mode:requested,project:project.value,flags:flags(),revision:auth.revision,confirm:true})
    renderAuth()
    $('#harness').disabled=requested==='project'
    if(requested==='project'){$('#harness').checked=false;$('#dshAuto').checked=false}
    $('#harness').parentElement.querySelector('small').textContent=requested==='project'?'当前已绑定单项目，不能同时授权全库。':'可读取全库内容，仅在可信设备上使用。'
    $('#scopeResult').textContent=requested==='project'?'已授权。请复制配置到工作区，再重启 Codex。':'已应用。请移除旧工作区中的手动配置并重启 Codex。'
   }catch(e){apply.disabled=false;$('#scopeResult').textContent=e.message}
  }
  copy.onclick=async()=>{
   const cfg=await api('access243',{op:'copy',revision:auth.revision})
   await copy243(cfg.text)
   $('#scopeResult').textContent='已复制。请仅粘贴至可信项目的 .codex/config.toml，勿分享配置。重启 Codex 后核对命令。'
  }
 }
 renderAuth()
 if(h.scoped){$('#harness').disabled=true;$('#harness').parentElement.querySelector('small').textContent='当前已绑定单项目，请先撤销单项目授权再启用。'}
 $('#dshCmd').value=h.command;$('#dshArgs').value=h.args.join('\n')
 for(const [id,t] of [['#copyDsh',h.yaml],['#copyRule',h.rule]])$(id).onclick=async e=>{await copy243(t);e.target.textContent='已复制'}
 const mode=$('#mode243')
 function update(){
  $('#modeHint').textContent=({always:'每轮保留必要入库规则，细节移到工具说明。',related:'减少无关轮次的输入。简短追问可能漏判，建议保留静默核对。',off:'本插件不再注入每轮提示。MCP 仍可按请求使用，已进入上下文的历史提示不会消失。'})[mode.value]
  for(const k of ['verify','project','noteHints'])$('#'+k).disabled=mode.value==='off'
 }
 function show(values){mode.value=values.mode;for(const k of Object.keys(defaults))if(k!=='mode')$('#'+k).checked=values[k];update()}
 mode.onchange=update;show(prefs)
 $('#aiReset').onclick=()=>show(defaults)
 $('#aiSave').onclick=async()=>{
  if(!$('#applyScope').disabled){$('#applyScope').focus();$('#scopeResult').textContent='访问范围有改动，请先点「应用访问范围」确认授权。';return}
  let values={mode:mode.value}
  for(let k in defaults)if(k!=='mode')values[k]=$('#'+k).checked
  if(values.dshAuto&&!values.harness){say('请先允许 Harness 全库接入或关闭 Harness 自动归档');return}
  await api('assistant243',{values});dlg.close();say('已保存，下一轮 Codex 钩子生效')
 }
}
async function davPanel(){
 const prefs=await api('webdav243',{op:'settings'})
 modal('<div class=tools243 id=dav243><h2>WebDAV 同步</h2><p>手动同步整个文献库，含回收站、PDF、附件、项目、收藏夹、笔记、批注与检索足迹。只连接你信任的私人目录，服务器可以读取这些资料。</p><label>WebDAV 目录地址<input id=davUrl type=url placeholder="https://dav.example.org/library/" autocomplete=off></label><div class=split243><label>用户名<input id=davUser autocomplete=off></label><label>密码或应用专用密码<input type=password id=davPass autocomplete=new-password></label></div><label class=option243><input id=rememberDav type=checkbox>在这台电脑上用 Windows 账户加密保存密码</label><small>同步目录为 LiteratureKing-v1。与 Zotero、EndNote 格式不互通。检索索引会在本机重建。请先结束其他设备的编辑。</small><hr><div id=davResult role=status></div><div class=btns id=davActions></div><div class=btns><button id=davTest>测试并保存</button><button id=davCompare class=primary>检查差异</button></div></div>')
 const url=$('#davUrl'),user=$('#davUser'),pass=$('#davPass'),keep=$('#rememberDav'),message=$('#davResult'),actions=$('#davActions'),panel=$('#dav243')
 if(macOS)keep.closest('label').style.display='none'
 url.value=prefs.address;user.value=prefs.user;keep.checked=prefs.saved;pass.placeholder=prefs.saved?'已保存，留空沿用':''
 message.textContent=prefs.last?'上次同步　'+prefs.last.replace('T',' '):'尚未同步'
 panel.oninput=()=>{actions.replaceChildren();message.textContent='请重新检查连接和差异'}
 dlg.addEventListener('close',()=>{pass.value='';if(panel.isConnected)panel.remove()},{once:true})
 async function perform(op,state={}){
  const writable=['push','pull','merge'].includes(op)
  if(writable&&!confirm((op==='merge'?'尝试逐篇合并两端独立修改的题录和笔记。将备份本机。同篇冲突或文件变化会停止。':op==='pull'?'先备份本机，再用远端快照替换本机库。请确保没有其他程序正在录入或编辑。':'向此 WebDAV 目录上传完整题录、笔记、足迹及相关文件。远端会保留旧版本。')+'\n'+url.value+'\n确认继续？'))return
  const locked=dlg.querySelectorAll('input,button')
  const block=e=>e.preventDefault()
  try{
   locked.forEach(b=>b.disabled=true);dlg.addEventListener('cancel',block)
   actions.replaceChildren();message.textContent=writable?'正在同步并校验文件，请保持窗口打开…':'正在检查…'
   await pending
   if($('#saved')?.textContent.includes('未保存'))throw Error('有未保存的笔记，请先处理')
   let d=await api('webdav243',{op,address:url.value.trim(),user:user.value.trim(),password:pass.value,remember:keep.checked,local:state.local,remote:state.remote,resolve:state.action==='conflict'})
   if(d.message){
    message.textContent=d.message;if(op==='test'&&keep.checked){pass.value='';pass.placeholder='已保存，留空沿用'}
    if(op==='pull'||op==='merge'){openDocs.clear();await homeView()}
    return
   }
   message.textContent='本机 '+d.count+' 篇，'+d.files+' 个文件　·　远端 '+d.other+' 篇　'+(d.at||'').replace('T',' ')+'。'+({push:'可以上传本机变更。',pull:'远端有更新，拉取前会完整备份本机。',same:'两端一致。',conflict:'两端均有修改。可尝试逐篇合并已有文献，或确认保留哪一端。'})[d.action]
   for(let [dir,label] of [['merge','尝试逐篇合并'],['push','上传本机版本'],['pull','拉取远端版本']]){
    if(d.action!==dir&&d.action!=='conflict')continue
    const b=document.createElement('button');b.textContent=label;b.onclick=()=>perform(dir,d);actions.append(b)
   }
  }catch(e){message.textContent=e.message}
  finally{locked.forEach(b=>b.disabled=false);dlg.removeEventListener('cancel',block)}
 }
 $('#davTest').onclick=()=>perform('test');$('#davCompare').onclick=()=>perform('check')
}
let appearance243=JSON.parse(document.getElementById('appearance243').textContent)
const system243=matchMedia('(prefers-color-scheme: dark)')
function contrast243(hex){
 const [r,g,b]=hex.slice(1).match(/../g).map(x=>parseInt(x,16))
 const hi=Math.max(r,g,b),lo=Math.min(r,g,b),d=hi-lo
 const hue=!d?220:60*(hi===r?(g-b)/d:hi===g?(b-r)/d+2:(r-g)/d+4)
 return ((hue+540)%360)
}
function cat243(){
 const cover=document.querySelector('article .cover')
 if(!cover)return
 let canvas=$('#cat243')
 if(!canvas){
  canvas=document.createElement('canvas');canvas.id='cat243';canvas.setAttribute('aria-hidden','true')
  cover.parentNode.insertBefore(canvas,cover)
 }
 const pic=cat243.pic??=new Image()
 if(!pic.src){pic.onload=()=>cat243();pic.src='assets243/cat.png';return}
 if(!pic.naturalWidth)return
 const css=getComputedStyle(document.body),color=css.getPropertyValue('--accent').trim()
 const contrast=css.getPropertyValue('--opposite').trim(),night=document.body.dataset.dark==='true'
 const key=color+'/'+contrast+'/'+night
 if(canvas.dataset.key===key)return
 canvas.dataset.key=key
 canvas.width=pic.naturalWidth;canvas.height=pic.naturalHeight
 const ctx=canvas.getContext('2d',{willReadFrequently:true})
 ctx.drawImage(pic,0,0)
 const im=ctx.getImageData(0,0,canvas.width,canvas.height),p=im.data
 function rgb(value){ctx.fillStyle=value;ctx.fillRect(0,0,1,1);return ctx.getImageData(0,0,1,1).data}
 const ink=rgb(color),warm=rgb(contrast);if(night)for(let j=0;j<3;j++)ink[j]=ink[j]*.65+86
 for(let i=0;i<p.length;i+=4){
  const r=p[i],g=p[i+1],b=p[i+2],a=Math.min(r,g,b),d=Math.max(r,g,b)-a
  const tone=b>r&&b>g?ink:warm
  const amount=(255-a)
  p[i+3]=Math.round(p[i+3]*amount/255)
  if(!amount)continue
  const saturation=d/amount
  for(let k=0;k<3;k++)p[i+k]=Math.round((night?235:26)*(1-saturation)+tone[k]*saturation)
 }
 ctx.putImageData(im,0,0)
}
function applyLook243(v){
 const dark=v.mode==='dark'||(v.mode==='system'&&system243.matches)
 const style=document.body.style
 document.body.dataset.dark=String(dark);document.body.dataset.density=v.density
 applyTheme(v.color)
 style.setProperty('--font243',v.size+'px')
 style.setProperty('--tint243',v.tint+'%')
 style.setProperty('--opposite','hsl('+((contrast243(v.color)+v.contrast*3.6)%360)+' 93% 53%)')
 if(dark)style.setProperty('--b','color-mix(in srgb,'+v.color+' 57%,white)')
 for(const img of document.querySelectorAll('header img,link[rel=icon]')){
  const url='/favicon.ico?color='+v.color.slice(1)
  if(img.tagName==='LINK')img.href=url;else img.src=url
 }
 clearTimeout(cat243.timer);cat243.timer=setTimeout(cat243,100)
}
function themeSettings(){
 const v={...appearance243}
 const tones={'海蓝':'#2657bf','青竹':'#087b70','松柏':'#32744c','鸢尾':'#7350b1','蔷薇':'#ac426d','赤陶':'#ae4c33','琥珀':'#ac6a19','石墨':'#405269'}
 modal('<div class=tools243 id=themeSettings><h2>外观与主题色</h2><div class=split243><label>外观<select id=lookMode><option value=light>浅色</option><option value=dark>深色</option><option value=system>跟随系统</option></select></label><label>间距<select id=lookDensity><option value=compact>紧凑</option><option value=normal>标准</option><option value=relaxed>宽松</option></select></label></div><div class=palettes>'+Object.entries(tones).map(([name,hex])=>'<button data-color="'+hex+'"><i style="--dot:'+hex+'"></i>'+name+'</button>').join('')+'</div><div class=row><b class=grow>自定义主题色</b><input id=themePick type=color aria-label=主题色><input id=themeHex maxlength=7 aria-label=颜色值></div><div class=split243><label>界面字号 <output id=sizeOut></output><input id=lookSize type=range min=12 max=19></label><label>背景着色 <output id=tintOut></output><input id=lookTint type=range min=0 max=100></label></div><label>插图对比色 <span id=oppositeDot></span><input id=lookContrast type=range min=0 max=100></label><label>PDF 清晰度<select id=lookQuality><option value=auto>自适应 · 按屏幕像素重绘</option><option value=high>高清 · 适合大屏与小字</option><option value=light>节省内存</option></select></label><div class=row><button id=themeReset>恢复默认</button><span class=grow></span><button id=themeSave class=primary>保存外观</button></div></div>')
 const save=$('#themeSave'),hex=$('#themeHex'),picker=$('#themePick')
 const fields={mode:'#lookMode',density:'#lookDensity',size:'#lookSize',tint:'#lookTint',contrast:'#lookContrast',quality:'#lookQuality'}
 function update(typed=false){
  applyLook243(v)
  picker.value=v.color;if(!typed)hex.value=v.color.toUpperCase()
  save.disabled=false
  $('#sizeOut').value=v.size+' px';$('#tintOut').value=v.tint+'%'
  for(const [k,id] of Object.entries(fields))$(id).value=v[k]
  dlg.querySelectorAll('[data-color]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.color===v.color))
 }
 for(const [k,id] of Object.entries(fields))$(id).oninput=e=>{v[k]=e.target.type==='range'?Number(e.target.value):e.target.value;update()}
 dlg.querySelectorAll('[data-color]').forEach(b=>b.onclick=()=>{v.color=b.dataset.color;update()})
 picker.oninput=()=>{v.color=picker.value;update()}
 hex.oninput=()=>{const c='#'+hex.value.trim().replace(/^#/,'').toLowerCase();if(!/^#[\da-f]{6}$/.test(c)){save.disabled=true;return}v.color=c;update(true)}
 $('#themeReset').onclick=()=>{Object.assign(v,{mode:'light',color:originalTheme,tint:45,contrast:0,size:14,density:'normal',quality:'auto'});update()}
 dlg.addEventListener('close',()=>applyLook243(appearance243),{once:true})
 save.onclick=async()=>{
  appearance243=await api('appearance243',v);chosenTheme=appearance243.color
  dlg.close();say('已保存外观');if(flow)sharpen243(flow)
 }
 update()
}
system243.addEventListener('change',()=>applyLook243(appearance243))
