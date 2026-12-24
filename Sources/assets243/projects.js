/* Additive, mixed-state assignment. Untouched groups keep their own memberships. */
function projectScope(p,n){return n?'~'+JSON.stringify([p,n]):'/'+p}
function activeProject(){
 if(scope.startsWith('~'))return JSON.parse(scope.slice(1))
 return [scope.startsWith('/')?scope.slice(1):'','']
}
function bindProjects(){
 for(const el of document.querySelectorAll('aside .branch [data-s]')){
  const sub=el.classList.contains('chatNode')
  const [p,n]=sub?JSON.parse(el.dataset.s.slice(1)):[el.dataset.s.slice(1),'']
  el.oncontextmenu=e=>{e.preventDefault();projectManager(p,n)}
  if(!sub)continue
  el.ondragover=e=>{if(e.dataTransfer.types.includes('application/papers'))e.preventDefault()}
  el.ondrop=async e=>{
   e.preventDefault();e.stopPropagation()
   const data=e.dataTransfer.getData('application/papers')
   if(!data)return
   await api('projects',{op:'assign',ids:JSON.parse(data),sub:[[p,n,true]]})
   await listing(current?.id)
   say('已加入 '+n)
  }
 }
}
function projectManager(parent,child,initial){
 const [p,n]=parent===undefined?activeProject():[parent,child||'']
 const projects=Object.keys(stats.projects).sort((a,b)=>a.localeCompare(b,'zh-CN'))
 const mode=initial||(!projects.length?'createMain':n?'renameGroup':'renameMain')
 const modes={createMain:'新建主项目',renameMain:'管理主项目',createGroup:'新建附属项目',renameGroup:'管理附属项目'}
 const available=Object.keys(modes).filter(k=>k==='createMain'||(projects.length&&(k!=='renameGroup'||stats.chats.length)))
 modal('<form id="pkManage" class="panel250"><h2>管理科研项目</h2><div class="pkTabs">'+available.map(k=>'<button type=button data-op="'+k+'">'+modes[k]+'</button>').join('')+
 '</div><label id=pkParentLabel>主项目<select id=pkParent></select></label><label id=pkOldLabel>附属项目<select id=pkOld></select></label><label id=pkDestLabel>归入主项目<select id=pkDest></select></label>'+
 '<label><span id=pkNameLabel></span><input id=pkName required autocomplete=off></label><p id=pkHint></p><div class="row"><button type=button id=pkRemove>移除附属项目</button><div class=grow></div>'+btn('取消','dlg.close()')+'<button id=pkSubmit class=primary>保存</button></div></form>')
 const form=$('#pkManage'),parentEl=$('#pkParent'),prev=$('#pkOld'),target=$('#pkDest'),name=$('#pkName')
 let action
 function fill(){
  const project=parentEl.value
  prev.innerHTML=options(stats.chats.filter(v=>v[0]===project).map(v=>v[1]))
  if(project===p&&n)prev.value=n
  target.value=project
  name.value=action==='renameMain'?project:action==='renameGroup'?prev.value:''
  if(action==='renameGroup')target.onchange()
 }
 function show(k){
  action=k
  form.querySelectorAll('[data-op]').forEach(b=>b.setAttribute('aria-pressed',String(k===b.dataset.op)))
  const list=k==='renameGroup'?projects.filter(pr=>stats.chats.some(r=>r[0]===pr)):projects
  parentEl.innerHTML=options(list);target.innerHTML=options(projects)
  if(list.includes(p))parentEl.value=p
  $('#pkParentLabel').hidden=k==='createMain'
  $('#pkDestLabel').hidden=$('#pkOldLabel').hidden=k!=='renameGroup'
  $('#pkRemove').hidden=k!=='renameGroup'&&(k!=='renameMain'||stats.projects[parentEl.value]>0)
  $('#pkRemove').textContent=k==='renameMain'?'移除空主项目':'移除附属项目'
  $('#pkNameLabel').textContent=k.startsWith('create')?'名称':'新名称'
  name.placeholder=k.endsWith('Main')?'主项目名称，可用 / 分层':'附属项目名称'
  $('#pkHint').textContent={createMain:'可用 / 建立多级目录。',renameMain:'用 / 调整目录层级。更名会更新下级目录和项目链接，原项目的助手与插件需重新授权。',createGroup:'可先建立空的附属项目，再勾选或拖入文献。'}[k]||''
  fill()
  name.focus();name.select()
 }
 target.onchange=()=>{$('#pkHint').textContent=target.value===parentEl.value?'改名后，原始对话名仍保留在检索足迹里。':'转移后，文献会同时加入新主项目，保留原主项目及其他归属。'}
 parentEl.onchange=()=>{fill();if(action==='renameMain')$('#pkRemove').hidden=stats.projects[parentEl.value]>0}
 prev.onchange=()=>name.value=prev.value
 for(const b of form.querySelectorAll('[data-op]'))b.onclick=()=>show(b.dataset.op)
 show(available.includes(mode)?mode:'createMain')
 async function save(op){
  const data={op,name:name.value.trim(),project:parentEl.value}
  if(op==='renameMain')data.old=data.project
  if(op==='removeMain'&&!confirm('确认移除空项目「'+data.project+'」？历史足迹会保留。'))return
  if(op==='renameGroup'||op==='removeGroup'){
   data.old=prev.value;data.target=target.value
   if(op==='removeGroup'){
    if(!confirm('移除附属项目「'+prev.value+'」和它的归类关联？文献、主项目和检索足迹会保留。'))return
    data.name=prev.value;data.target=data.project
   }
  }
  if(op==='renameMain'&&!confirm('更名将同步调整下级项目目录，原项目的助手与插件授权会失效。继续吗？'))return
  if(op==='renameGroup'&&data.target!==data.project&&!confirm('确定转移该附属项目？所有关联文献将同时加入新主项目。'))return
  const result=await api('projects',data)
  const [pr,sub]=Array.isArray(result)?result:[result,'']
  closed.delete(pr);dlg.close()
  openScope(pr?projectScope(pr,op==='removeGroup'?'':sub):'');say('已更新科研项目')
 }
 $('#pkRemove').onclick=()=>save(action==='renameMain'?'removeMain':'removeGroup')
 form.onsubmit=e=>{e.preventDefault();return save(action)}
}

async function allProjectResults(){
 const ids=await api('search',{scope,q:query,field:filter,advanced,ids_only:true,sort:ordering})
 if(!ids.length)return alert('当前范围没有文献')
 if(confirm('将调整当前范围内全部 '+ids.length+' 篇文献的归属，包括其他页。继续选择项目吗？'))await assignProjects(ids)
}
async function assignProjects(ids){
 if(!ids?.length)return say('请先勾选文献')
 const [state,info]=await Promise.all([api('projects',{op:'selection',ids}),api('stats')])
 if(!Object.keys(info.projects).length)return projectManager('','','createMain')
 const mainCounts=new Map(state.main)
 const groups=info.chats
 const total=ids.length
 modal('<form id=pkAssign><h2>调整项目归属 <small>已选 '+total+' 篇</small></h2>'+
 '<p>勾选加入，取消勾选移出。'+(total>1?'横线表示部分文献已加入，保留横线即可维持原状。':'一篇文献可同时属于多个项目。')+'</p>'+
 '<input type=search id=pkFilter aria-label="筛选项目" placeholder="查找主项目或附属项目" autocomplete=off><div id=pkList></div>'+
 '<small id=pkCount role=status></small><div class="row"><div class=grow></div>'+btn('取消','dlg.close()')+'<button id=pkApply class=primary disabled>保存归属</button></div></form>')
 const items=[]
 function line(project,name,count){
  const i=items.push({project,name,count,start:count===total?true:count?null:false})-1
  return '<label class="'+(name?'pkChild':'pkMain')+'"><input type=checkbox data-index="'+i+'"><span class=grow>'+esc(name||project)+'</span><small>'+(name?'附属项目':'主项目')+(total>1?' · '+count+'/'+total:'')+'</small></label>'
 }
 $('#pkList').innerHTML=Object.keys(info.projects).sort((a,b)=>a.localeCompare(b,'zh-CN')).map(p=>
  '<div class=pkBlock>'+line(p,'',mainCounts.get(p)||0)+groups.filter(g=>g[0]===p).map(([pr,n])=>line(p,n,state.sub.find(([a,b])=>p===a&&n===b)?.[2]||0)).join('')+'</div>').join('')
 const value=t=>t.box.indeterminate?null:t.box.checked
 function set(t,v){t.box.checked=v===true;t.box.indeterminate=v===null}
 function changes(){return items.filter(t=>value(t)!==t.start&&value(t)!==null)}
 function refresh(){
  const dirty=changes()
  $('#pkCount').textContent=dirty.length?'将更改 '+dirty.length+' 项归属，其他项目保持原状。':'选择附属项目时会自动加入所属主项目。'
  $('#pkApply').disabled=!dirty.length
 }
 items.forEach((t,i)=>{
  t.box=$('#pkList [data-index="'+i+'"]')
  set(t,t.start)
  t.box.onchange=()=>{
   const related=items.filter(k=>k.project===t.project)
   if(t.name&&t.box.checked)set(related[0],true)
   if(!t.name&&!t.box.checked)related.slice(1).forEach(k=>set(k,false))
   refresh()
  }
 })
 refresh()
 $('#pkFilter').oninput=e=>{
  const q=e.target.value.toLowerCase().trim()
  for(const block of document.querySelectorAll('.pkBlock')){
   const match=block.querySelector('.pkMain span').textContent.toLowerCase().includes(q)
   for(const el of block.querySelectorAll('.pkChild'))el.hidden=!match&&!el.querySelector('span').textContent.toLowerCase().includes(q)
   block.hidden=!match&&!block.querySelector('.pkChild:not([hidden])')
  }
 }
 $('#pkAssign').onsubmit=async e=>{
  e.preventDefault()
  const dirty=changes(),main=[],sub=[]
  for(const t of dirty){
   if(t.name)sub.push([t.project,t.name,value(t)])
   else main.push([t.project,value(t)])
  }
  if(main.some(r=>!r[1])&&!confirm('移出主项目也会移出它下面的附属项目。保留原文、笔记与历史足迹，确认继续吗？'))return
  const focus=current?.id
  $('#pkApply').disabled=true
  try{
   await api('projects',{op:'assign',ids,main,sub})
   dlg.close()
   await listing(focus)
   say('已更新 '+ids.length+' 篇文献的项目归属')
  }finally{if($('#pkApply'))refresh()}
 }
}

let undoBusy=false
async function undoLast(){
 if(undoBusy||dlg.open)return
 undoBusy=true
 try{
  await pending
  const step=await api('undo')
  if(!step.ticket)return say('暂无可撤销的操作')
  const id=current?.id,page=pg,reader=reading,home=!!$('.cover'),noteOpen=$('#note')?.closest('details')?.open
  const prompt='撤销「'+step.label+'」？\n'+step.stamp.replace('T',' ')+(step.sensitive?'\n同时恢复上一步之前的本机设置，可能重新启用已撤销的授权。':'')+(step.label.startsWith('WebDAV')?'\n只恢复本机状态，远端不变。':'')
  if(!confirm(prompt))return
  await api('undo',{ticket:step.ticket,confirm:true})
  if(step.settings){
   appearance243=await api('appearanceRead')
   chosenTheme=appearance243.color;applyLook243(appearance243)
   widths242=await api('widths242');layout()
  }
  const info=await api('stats'),[p,n]=activeProject()
  if(p&&(!(p in info.projects)||n&&!info.chats.some(v=>v[0]===p&&v[1]===n))){
   scope=p in info.projects?'/'+p:'';offset=0
  }
  if(scope.startsWith('@')&&!(await api('fav')).some(f=>f.id===+scope.slice(1)))scope=''
  if(id)openDocs.delete(id)
  if(home)await homeView()
  else if(reader&&id){
   const paper=await api('get',{id}).catch(()=>null)
   if(paper?.file&&!paper.trash){endFlow();current=paper;await read(page)}
   else await listing()
  }else{
   await listing(id)
   if(noteOpen&&rows.some(r=>r.id===id)){
    await selectPaper(id)
    const details=$('#note')?.closest('details');if(details)details.open=true
   }
  }
  say('已撤销 · '+step.label)
 }finally{undoBusy=false}
}
document.addEventListener('keydown',e=>{
 if(!(e.ctrlKey||e.metaKey)||e.shiftKey||e.altKey||e.key.toLowerCase()!=='z'||dlg?.open)return
 if(e.target.isContentEditable||e.target.closest('input:not([type=checkbox]),textarea,select,[role=textbox]'))return
 e.preventDefault()
 if(!e.repeat)undoLast()
})
