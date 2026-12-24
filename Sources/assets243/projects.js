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
  if(!sub&&!Object.hasOwn(stats.projects,p))continue
  const edit=document.createElement('button')
  edit.className='edit251';edit.textContent='⋯';edit.title='编辑'+(sub?'附属项目':'主项目')+'「'+(n||p)+'」'
  edit.setAttribute('aria-label',edit.title)
  if(sub){
   const row=document.createElement('div');row.className='row group251'
   el.before(row);row.append(el,edit)
  }else el.after(edit)
  edit.onclick=()=>projectManager(p,n)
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
 const op=initial||(n?'renameGroup':'renameMain')
 const group=op.endsWith('Group'),create=op.startsWith('create')
 const title={createMain:'新建主项目',createGroup:'新建附属项目',renameMain:'编辑主项目',renameGroup:'编辑附属项目'}[op]
 modal('<form id=pkManage class=panel250><h2>'+title+'</h2>'+
 (!create?'<p>'+esc([p,n].filter(Boolean).join(' / '))+' · '+(group?'更改整个附属项目，原对话名仍保留在检索足迹里。':'更名会同步调整下级目录，助手和插件需重新授权。')+'</p>':'')+
 (group?'<label>所属主项目<select id=pkParent>'+options(projects)+'</select></label>':'')+
 '<label>'+(create?'名称':'新名称')+'<input required id=pkName autocomplete=off placeholder="'+(group?'附属项目名称':'主项目名称，可用 / 分层')+'"></label>'+
 '<div class=row>'+(!create&&(group||!stats.projects[p])?'<button type=button id=pkRemove>'+(group?'移除附属项目':'移除空主项目')+'</button>':'')+'<div class=grow></div>'+btn('取消','dlg.close()')+'<button class=primary id=pkSubmit>'+(create?'创建':'保存')+'</button></div></form>')
 if(group&&projects.includes(p))$('#pkParent').value=p
 const input=$('#pkName')
 input.value=create?'':n||p;input.focus();input.select()
 async function save(remove){
  const target=$('#pkParent')?.value||p
  const data={op:remove?(group?'removeGroup':'removeMain'):op,project:create?target:p,name:remove?n||p:input.value.trim()}
  if(!create)data.old=n||p
  if(!remove&&group)data.target=target
  if(remove&&!confirm('确认移除「'+(n||p)+'」？保留文献、原文和检索足迹。'))return
  if(!remove&&op==='renameMain'&&!confirm('更名后项目的助手与插件需重新授权，继续吗？'))return
  if(!remove&&op==='renameGroup'&&target!==p&&!confirm('整个附属项目转到「'+target+'」，其文献会同时加入新主项目，保留原主项目。继续吗？'))return
  const result=await api('projects',data)
  const [pr,sub]=Array.isArray(result)?result:[result,'']
  closed.delete(pr);dlg.close()
  openScope(pr?projectScope(pr,remove?'':sub):'');say('已更新科研项目')
 }
 if($('#pkRemove'))$('#pkRemove').onclick=()=>save(true)
 $('#pkManage').onsubmit=e=>{e.preventDefault();return save(false)}
}

// The basket belongs to a query, not a page or the currently highlighted paper.
const basket251=new Set()
let range251='',whole251=false
function key251(){return JSON.stringify([scope,query,filter,advanced])}
function reset251(){
 basket251.clear();whole251=false;range251=key251()
}
function chosen251(){
 return range251===key251()&&$('#pickPage')?[...basket251]:[]
}
function basketUI251(){
 if(range251!==key251())reset251()
 const [p,n]=activeProject(),group=n&&stats.chats.find(r=>r[0]===p&&r[1]===n)
 const text=group?'全选该附属项目（'+group[2]+' 篇）':query||advanced?'全选搜索结果':'全选全部页'
 return '<div class="range pickRow"><span>第 '+(offset/40+1)+' 页 · '+Math.min(40,rows.length)+' 篇</span>'+
 (rows.length&&scope!=='回收站'?'<label class=pkAll><input type=checkbox id=pickPage>全选本页</label>'+
 (group||rows.length>40||offset?'<button id=pickAll>'+text+'</button>':''):'')+
 '</div><div class=pickBar hidden><strong role=status id=pickCount></strong><button id=changeGroup class=primary>更改附属项目</button><button id=addFavorite>加入收藏夹</button><button id=changeMain>调整主项目</button><button id=clearPick>取消选择</button></div>'
}
function paint251(){
 const page=$('#pickPage')
 if(!page)return
 const boxes=[...area.querySelectorAll('.sel')]
 for(const el of boxes)el.checked=basket251.has(+el.value)
 const count=boxes.filter(el=>el.checked).length
 page.checked=!!count&&count===boxes.length
 page.indeterminate=count>0&&count<boxes.length
 $('.pickBar').hidden=!basket251.size
 $('#pickCount').textContent='已选 '+basket251.size+' 篇'+(whole251?' · 整个附属项目':basket251.size>count?' · 含其他页':'')
}
function bind251(){
 if(!$('#pickPage'))return
 const boxes=area.querySelectorAll('.sel')
 const set=(b,on)=>{whole251=false;if(on)basket251.add(+b.value);else basket251.delete(+b.value)}
 for(const b of boxes){
  b.setAttribute('aria-label','选择 '+b.closest('.paper').querySelector('strong').textContent)
  b.onchange=()=>{set(b,b.checked);paint251()}
 }
 $('#pickPage').onchange=e=>{for(const b of boxes)set(b,e.target.checked);paint251()}
 if($('#pickAll'))$('#pickAll').onclick=async e=>{
  const button=e.currentTarget,group=scope.startsWith('~')
  button.disabled=true
  try{
   const ids=await api('search',group?{scope,ids_only:true}:{scope,q:query,field:filter,advanced,ids_only:true,sort:ordering})
   if(!button.isConnected)return
   reset251();for(const id of ids)basket251.add(id)
   whole251=group;paint251()
  }finally{button.disabled=false}
 }
 $('#clearPick').onclick=()=>{reset251();paint251()}
 $('#changeGroup').onclick=()=>move251(chosen251(),true)
 $('#addFavorite').onclick=()=>favorite251(chosen251(),true)
 $('#changeMain').onclick=()=>assignProjects(chosen251(),true)
 paint251()
}
async function after251(batch,refreshList=true){
 if(batch){reset251();paint251()}
 if(reading){
  const id=current.id
  await pending
  const d=await api('get',{id})
  if(!reading||current?.id!==id)return
  Object.assign(current,d)
  renderDetails251(current,$('#detailPane'))
 }else if(refreshList){
  if(offset){
   const test=await api('search',{scope,q:query,field:filter,advanced,sort:ordering,offset,limit:1})
   if(!test.length)offset=0
  }
  await listing(current?.id)
 }else await sidebar()
}
function actions251(label){
 return '<div class="row confirm251"><div class=grow></div>'+btn('取消','dlg.close()')+'<button class=primary id=apply251>'+label+'</button></div>'
}
async function move251(ids,batch=false){
 if(!ids.length)return say('请先选择文献')
 const [p,n]=activeProject()
 const [state,info]=await Promise.all([api('projects',{op:'selection',ids}),api('stats')])
 const projects=Object.keys(info.projects).sort((a,b)=>a.localeCompare(b,'zh-CN'))
 if(!projects.length)return projectManager('','','createMain')
 const groups=state.sub,from=groups.findIndex(([a,b])=>a===p&&b===n)
 const initial=from>=0?from:groups.length===1&&groups[0][2]===ids.length?0:-1
 modal('<form id=move251 class="panel250 pop251"><h2>更改附属项目</h2><p class=selected251>已选 '+ids.length+' 篇'+(batch&&whole251?' · 整个附属项目':'')+'</p>'+
 (groups.length?'<label>从哪里移出<select id=from251><option value="-1">不移出，只加入新项目</option>'+groups.map(([a,b,c],i)=>'<option value="'+i+'">'+esc(a+' / '+b)+'（'+c+' 篇）</option>').join('')+(groups.length>1?'<option value="-2">替换选中文献的全部附属项目</option>':'')+'</select></label>':'')+
 '<label>目标主项目<select id=main251>'+options(projects)+'</select></label>'+
 '<label>目标附属项目<select id=to251></select></label><input id=new251 hidden maxlength=160 placeholder="新附属项目名称" aria-label="新附属项目名称">'+
 '<p id=preview251></p>'+actions251('确认更改')+'</form>')
 const src=$('#from251'),parent=$('#main251'),dest=$('#to251'),input=$('#new251'),apply=$('#apply251')
 if(src)src.value=String(initial)
 parent.value=projects.includes(p)?p:state.main[0]?.[0]||projects[0]
 const old=()=>groups[src?+src.value:-1]
 const replaceAll=()=>src?.value==='-2'
 function preview(){
  const row=old(),adding=dest.value==='new',remove=dest.value==='remove'
  input.hidden=!adding;input.required=adding
  const name=adding?input.value.trim():dest.selectedOptions[0]?.textContent
  apply.disabled=!dest.value||(!remove&&(!name||row&&parent.value===row[0]&&name===row[1]))
  apply.textContent=remove?'确认移出':replaceAll()?'确认替换':row?'确认移动':'确认加入'
  $('#preview251').textContent=(replaceAll()?'移出选中文献原有的全部附属项目。':row?'从「'+row[1]+'」移出 '+row[2]+' 篇。':'')+
   (!remove&&dest.value&&name?'将 '+ids.length+' 篇加入「'+parent.value+' / '+name+'」。':'')+
   (replaceAll()?'保留主项目、原文和检索足迹。':'保留其他归属、原文和检索足迹。')
 }
 function fill(){
  const list=info.chats.filter(([a,b])=>a===parent.value&&!(old()?.[0]===a&&old()?.[1]===b))
  dest.innerHTML='<option value="">请选择附属项目</option>'+list.map(([,b],i)=>'<option value="g'+i+'">'+esc(b)+'</option>').join('')+
   '<option value="new">＋ 新建附属项目</option>'+(old()?'<option value="remove">仅从原附属项目移出</option>':'')
  if(!list.length&&!old())dest.value='new'
  preview()
 }
 if(src)src.onchange=fill
 parent.onchange=fill;dest.onchange=()=>{preview();if(!input.hidden)input.focus()};input.oninput=preview;fill()
 $('#move251').onsubmit=async e=>{
  e.preventDefault();if(apply.disabled)return
  const row=old(),sub=[],data={ids,op:'assign',sub}
  if(row)sub.push([row[0],row[1],false])
  if(replaceAll()){
   if(!confirm('将所选 '+ids.length+' 篇的附属项目统一替换为目标项目？其他附属项目关联将被移除。'))return
   for(const [a,b] of groups)sub.push([a,b,false])
  }
  if(dest.value!=='remove'){
   const name=dest.value==='new'?input.value.trim():dest.selectedOptions[0].textContent
   if(dest.value==='new')data.create=[parent.value,name]
   sub.push([parent.value,name,true])
  }
  apply.disabled=true
  try{
   await api('projects',data)
   closed.delete(parent.value);dlg.close();await after251(batch)
   say('已更改 '+(dest.value==='remove'?row[2]:ids.length)+' 篇的附属项目 · 可撤销')
  }finally{apply.disabled=false}
 }
}
async function favorite251(ids,batch=false){
 if(!ids.length)return say('请先选择文献')
 favs=await api('fav')
 const single=ids.length===1,prior=single?await api('fav',{op:'get',id:ids[0]}):[]
 modal('<form class="panel250 pop251" id=favorite251><h2>加入收藏夹</h2><p class=selected251>已选 '+ids.length+' 篇'+(batch&&whole251?' · 整个附属项目':'')+'</p>'+
 (favs.length?'<div id=favList>'+favs.map(f=>'<label><input type=checkbox value="'+f.id+'" '+(prior.includes(f.id)?'checked':'')+'>'+esc(favPath(f.id))+'</label>').join('')+'</div>':'')+
 '<label>新建收藏夹<input type=text maxlength=120 id=newFav251 placeholder="可选，输入名称后一起收藏"></label><p>'+
 (single?'勾选加入，取消勾选移出。':'只加入勾选的收藏夹，已有收藏保留。')+'不会改变项目或移动原文。</p>'+actions251('保存收藏')+'</form>')
 const form=$('#favorite251'),go=$('#apply251')
 function changes(){
  const chosen=[...form.querySelectorAll('input:checked')].map(e=>+e.value)
  return {add:chosen.filter(f=>!prior.includes(f)),remove:prior.filter(f=>!chosen.includes(f)),name:$('#newFav251').value.trim()}
 }
 form.oninput=()=>{const d=changes();go.disabled=!(d.name||d.add.length||d.remove.length)}
 form.oninput()
 form.onsubmit=async e=>{
  e.preventDefault();if(go.disabled)return
  const d=changes()
  go.disabled=true
  try{
   await api('fav',{op:'collect',ids,...d})
   dlg.close();await after251(batch,scope.startsWith('@'))
   say('已更新 '+ids.length+' 篇文献的收藏 · 可撤销')
  }finally{go.disabled=false}
 }
}
function rightTab251(which){
 if(!reading||!$('#detailPane'))return
 const detail=which==='details'
 $('#detailPane').hidden=!detail
 $('#notesPane').hidden=detail
 $('#notesTab').setAttribute('aria-pressed',String(!detail))
 $('#detailsTab').setAttribute('aria-pressed',String(detail))
 side.scrollTop=0
}

async function assignProjects(ids,batch=false){
 if(!ids?.length)return say('请先勾选文献')
 const [state,info]=await Promise.all([api('projects',{op:'selection',ids}),api('stats')])
 if(!Object.keys(info.projects).length)return projectManager('','','createMain')
 const mainCounts=new Map(state.main)
 const total=ids.length
 modal('<form id=pkAssign><h2>调整主项目 <small>已选 '+total+' 篇</small></h2>'+
 '<p>勾选加入，取消勾选移出。'+(total>1?'横线表示只有部分文献已加入。':'一篇文献可同时属于多个主项目。')+'</p>'+
 '<input type=search id=pkFilter aria-label="筛选主项目" placeholder="查找主项目" autocomplete=off><div id=pkList></div>'+
 '<small id=pkCount role=status></small><div class="row"><div class=grow></div>'+btn('取消','dlg.close()')+'<button id=pkApply class=primary disabled>保存归属</button></div></form>')
 const items=Object.keys(info.projects).sort((a,b)=>a.localeCompare(b,'zh-CN')).map(project=>{
  const count=mainCounts.get(project)||0
  return {project,count,start:count===total?true:count?null:false}
 })
 $('#pkList').innerHTML=items.map((t,i)=>'<label class="pkMain"><input type=checkbox data-index="'+i+'"><span class=grow>'+esc(t.project)+'</span><small>'+t.count+'/'+total+'</small></label>').join('')
 const changes=()=>items.filter(t=>!t.box.indeterminate&&t.box.checked!==t.start)
 function refresh(){
  const dirty=changes()
  $('#pkCount').textContent=dirty.length?'将更改 '+dirty.length+' 个主项目，其他项目保持原状。':'没有改动的项目保持原状。'
  $('#pkApply').disabled=!dirty.length
 }
 items.forEach((t,i)=>{
  t.box=$('#pkList [data-index="'+i+'"]')
  t.box.checked=t.start===true;t.box.indeterminate=t.start===null;t.box.onchange=refresh
 })
 refresh()
 $('#pkFilter').oninput=e=>{
  const q=e.target.value.toLowerCase().trim()
  for(const t of items)t.box.closest('label').hidden=!t.project.toLowerCase().includes(q)
 }
 $('#pkAssign').onsubmit=async e=>{
  e.preventDefault()
  const main=changes().map(t=>[t.project,t.box.checked])
  if(main.some(r=>!r[1])&&!confirm('移出主项目也会移出它下面的附属项目。保留原文、笔记与历史足迹，确认继续吗？'))return
  $('#pkApply').disabled=true
  try{
   await api('projects',{op:'assign',ids,main})
   dlg.close()
   await after251(batch)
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
  reset251()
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
