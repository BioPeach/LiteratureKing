'use strict';
const client250=v=>({codex:'Codex',work:'ChatGPT Work',deepseek:'DeepSeek Harness'})[v]||'历史来源未记录'
const service250=(op,x={})=>api('v250',{op,...x})
function clients250(auth,h){
 const option=(key,label,tip)=>'<label class=option243><input type=checkbox id='+key+'><span>'+label+'<small>'+tip+'</small></span></label>'
 $('#clients250').innerHTML='<h3>自动入库来源</h3><p class=muted>可以同时启用。来源记在检索足迹中，关闭自动入库不会删除历史。</p>'+
 option('codex','Codex','本机命令钩子和 MCP 需已授权。')+
 option('work','ChatGPT Work · 纯本地','仅支持能加载本机钩子和服务的会话。Work Cloud 不执行本地命令钩子。')+
 option('fallbackWork','共用客户端未标明来源时，归入 Work','默认归入 Codex。若两个工作区共用同一标识，请为 Work 环境单独设置 LK_ASSISTANT_SOURCE=work。')+
 option('finishRefs','Codex / Work · 结束时补录明确的 DOI','个人全库可选。仅处理本轮参考文献列表中的 DOI。需已确定归档项目，或在提问中写明“所属项目：项目名”。不保存回答正文，应用运行时尝试联网补全。')+
 option('dshAuto','DeepSeek Harness · 回答结束归档','下方需授权全库，并在 Harness 加载本地伴随插件。仅处理已完成回答中明确的文献标识。')+
 '<div class=row><select aria-label="Harness 归档项目" class=grow id=dshProject></select><button id=dshCopy>复制伴随插件配置</button></div><small id=dshResult>选定的项目写入复制出的配置。请在该项目的 Agent 作用域使用。</small>'
 for(const n of auth.projects)$('#dshProject').add(new Option(n,n))
 $('#dshCopy').disabled=!auth.projects.length
 $('#dshCopy').onclick=async()=>{try{
   const t=await service250('companion',{project:$('#dshProject').value})
   await copy243(t);$('#dshResult').textContent='已复制。与官方 MCP 客户端配置放入同一 Agent，再重启 Harness。'
 }catch(e){$('#dshResult').textContent=e.message}}
}
async function smart250(){
 const d=await service250('model')
 modal('<div class=panel250 id=smartBox><h2>智能检索</h2><p>模型生成中英文关键词，在本机检索。只发送下方问题，不发送文献或笔记。</p>'+
 '<textarea id=ask250 rows=3 placeholder="用一句话描述要找的文献"></textarea><div class=row><select class=grow aria-label="检索范围" id=field250></select><button class=primary id=plan250>生成检索词</button></div>'+
 '<div id=term250></div><div role=status id=status250></div><details id=cfg250><summary>模型 API 设置</summary>'+
 '<label>兼容 Chat Completions 的地址<input type=url id=url250 placeholder="https://example.org/v1" autocomplete=off></label>'+
 '<label>模型名称<input id=model250 placeholder="服务商给出的模型 ID"></label><label>API 密钥<input type=password autocomplete="new-password" id=key250></label>'+
 '<label class=row><input type=checkbox id=keep250>使用 Windows 账户加密记住密钥</label>'+
 '<div class=btns><button id=save250>保存设置</button><button id=clear250>清除配置</button></div><small>远程服务需 HTTPS。本机可用回环地址。保存配置后，点生成检索词才会联网。</small></details>'+
 '<div class=row><button id=local250>只用本地关键词</button><span class=grow></span><button id=find250 class=primary disabled>搜索所选词</button></div></div>')
 const id=s=>$('#'+s+'250'),status=id('status')
 id('ask').value=q.value
 id('field').innerHTML=field.innerHTML;id('field').value=field.value
 function fill(x){
  id('cfg').open=!x.endpoint;id('url').value=x.endpoint;id('model').value=x.model
  id('key').value='';id('key').placeholder=x.protected?'已加密保存，留空继续使用':'可留空，仅发给上方地址'
  id('keep').checked=x.protected
 }
 fill(d)
 let dirty=false
 id('cfg').oninput=e=>{if(['url250','model250'].includes(e.target.id))dirty=true}
 id('save').onclick=async()=>{try{
  const val=id('key').value
  const data=await service250('saveModel',{endpoint:id('url').value,model:id('model').value,key:val,remember:id('keep').checked})
  fill(data);if(!data.protected)id('key').value=val
  dirty=false;status.textContent='设置已保存，尚未发送问题。'
 }catch(e){status.textContent=e.message}}
 id('clear').onclick=async()=>{fill(await service250('saveModel',{clear:true}));dirty=false;status.textContent='已清除本机模型配置。'}
 id('local').onclick=()=>{q.value=id('ask').value;field.value=id('field').value;dlg.close();searchNow()}
 const terms=id('term'),find=id('find')
 id('ask').oninput=()=>{terms.replaceChildren();find.disabled=true}
 id('plan').onclick=async e=>{
  if(dirty){status.textContent='请先保存修改后的模型地址和名称。';return}
  const question=id('ask').value,b=e.target; b.disabled=true;status.textContent='正在生成检索词…';find.disabled=true;terms.replaceChildren()
  try{
   const list=await service250('expand',{query:question,key:id('key').value})
   if(!b.isConnected||question!==id('ask').value)return
   for(const t of list){
    const label=document.createElement('label'),input=document.createElement('input')
    input.type='checkbox';input.checked=true;input.value=t;label.append(input,t);terms.append(label)
   }
   status.textContent='任一词命中即显示。可以取消勾选不相关的词。';find.disabled=false
  }catch(err){status.textContent=err.message+'。仍可使用本地关键词。'}
  finally{b.disabled=false}
 }
 find.onclick=()=>{
  const rules=[...terms.querySelectorAll(':checked')].map(el=>[id('field').value,el.value])
  if(!rules.length){status.textContent='请至少选择一个词';return}
  if(!/^[\/@~]/.test(scope))scope=''
  advanced={rules,any:true};q.value='';query='';offset=0;ordering='题名或摘要优先';dlg.close();listing()
 }
}
async function plugins250(){
 const d=await service250('plugins')
 modal('<div class=panel250><h2>插件中心</h2><p>插件通过统一接口访问单个项目。仅返回允许的题录字段，不开放文件、笔记、足迹或写入。</p>'+
 '<div id=installed250></div><div id=run250></div><details id=add250><summary>安装插件</summary><p>选择 JSON 清单，或载入内置示例试用。</p>'+
 '<div class=row><input id=file250 type=file accept=".json" class=grow><button id=demo250>示例清单</button></div>'+
 '<div id=review250></div></details><div id=notice250 role=status></div></div>')
 const installed=$('#installed250'),notice=$('#notice250'),review=$('#review250'),run=$('#run250')
 $('#add250').open=!d.plugins.length
 function message(e){notice.textContent=e.message||String(e)}
 function button(label,handler){
  const b=document.createElement('button');b.textContent=label;b.onclick=async()=>{try{await handler()}catch(e){message(e)}};return b
 }
 for(const item of d.plugins){
  const m=item.manifest,card=document.createElement('div');card.className='plugin250'
  card.innerHTML='<strong>'+esc(m.name)+'</strong> · '+esc(item.project)+'<small>'+m.permissions.map(k=>esc(d.ops[k])).join(' · ')+'</small>'
  const controls=document.createElement('div');controls.className='btns'
  for(const method of m.permissions)controls.append(button(d.ops[method],()=>{
   const input=document.createElement('input'),out=document.createElement('pre')
   input.placeholder=method==='library.search'?'题名关键词':'文献编号';input.hidden=method==='library.count'
   run.replaceChildren(input,button('运行',async()=>{
    const params=method==='library.search'?{query:input.value}:method==='paper.metadata'?{paper_id:Number(input.value)}:{}
    const res=await service250('runPlugin',{request:{id:m.id,api:1,method,params}})
    out.textContent=JSON.stringify(res.result,null,2)
   }),out)
  }))
  controls.append(button('撤销',async()=>{if(confirm('立即撤销这个插件的项目权限？')){await service250('revoke',{id:m.id});await plugins250()}}))
  card.append(controls);installed.append(card)
 }
 async function inspect(data){
  review.replaceChildren()
  const m=await service250('inspect',{manifest:data})
  review.innerHTML='<div class=plugin250><strong>'+esc(m.name)+'</strong>　'+esc(m.id)+' · v1<p>请求权限　'+m.permissions.map(k=>esc(d.ops[k])).join('、')+'</p><div class=row><select id=project250 class=grow></select></div></div>'
  const select=$('#project250')
  for(const p of d.projects)select.add(new Option(p,p))
  if(!d.projects.length){notice.textContent='请先创建项目。';return}
  select.parentNode.append(button('确认授权',async()=>{
   if(!confirm('仅授权访问项目「'+select.value+'」的上述信息？'))return
   const {key}=await service250('install',{manifest:m,project:select.value,confirm:true})
   await plugins250()
   const n=$('#notice250')
   n.textContent='已安装。仅外部客户端需要授权密钥，仅本次可复制，请勿分享。'
   n.append(button('复制本机密钥',async()=>{await copy243(key);n.textContent='已复制，请妥善保存。'}))
  }))
 }
 $('#demo250').onclick=()=>inspect(d.example).catch(message)
 $('#file250').onchange=async e=>{try{const f=e.target.files[0];if(!f)return;if(f.size>16384)throw Error('清单超过 16 KiB');await inspect(JSON.parse(await f.text()))}catch(err){review.replaceChildren();message(err)}}
}
