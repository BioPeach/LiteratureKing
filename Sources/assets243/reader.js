'use strict';
function targetWidth243(width){
 const dpr=window.devicePixelRatio||1
 const quality=appearance243.quality
 const factor=quality==='high'?1.6:quality==='light'?1:1.22
 return Math.ceil(Math.max(quality==='light'?900:1550,width*dpr*factor))
}
async function raster243(page,width){
 const v=page.getViewport({scale:1})
 const cap=({high:20000000,auto:13500000,light:6500000})[appearance243.quality]
 const viewport=page.getViewport({scale:Math.min(targetWidth243(width)/v.width,Math.sqrt(cap/(v.width*v.height)),7310/Math.max(v.width,v.height))})
 const canvas=document.createElement('canvas')
 canvas.width=Math.ceil(viewport.width);canvas.height=Math.ceil(viewport.height)
 canvas.dataset.renderKey=key243(width)
 await page.render({canvasContext:canvas.getContext('2d',{alpha:false}),viewport}).promise
 return canvas
}
function key243(w){return [Math.round(w),devicePixelRatio,appearance243.quality].join('/')}
function sharpen243(state){
 if(!state||state!==flow)return
 clearTimeout(state.repaint243)
 const gen=state.sharpGen=(state.sharpGen||0)+1
 state.repaint243=setTimeout(async()=>{
  if(flow!==state||activeDoc?.id!==state.id)return
  try{
   const doc=await activeDoc.task.promise
   const mounted=[...state.mounted].sort((a,b)=>Math.abs(+a.dataset.page-pg)-Math.abs(+b.dataset.page-pg))
   for(const b of mounted){
    if(flow!==state||gen!==state.sharpGen)return
    const old=b.querySelector(':scope > canvas')
    if(!old||old.dataset.renderKey===key243(b.clientWidth))continue
    const page=await doc.getPage(+b.dataset.page)
    const fresh=await raster243(page,b.clientWidth)
    if(flow===state&&gen===state.sharpGen&&old.isConnected){old.replaceWith(fresh);old.width=old.height=0}
    page.cleanup()
   }
  }catch{ /* Keep the previous canvas when a tab closes during repaint. */ }
 },185)
}
function zoom243(delta,x,y){
 if(!flow)return
 const region=area.getBoundingClientRect(),bar=area.querySelector('nav').getBoundingClientRect()
 if(!(x>=region.left&&x<region.right&&y>=bar.bottom&&y<region.bottom)){x=(region.left+region.right)/2;y=(bar.bottom+region.bottom)/2}
 const b=document.elementFromPoint(x,y)?.closest('.pdfPage')||getBox(pg)
 if(!b)return
 const before=b.getBoundingClientRect()
 zoom=Math.max(45,Math.min(350,Math.round(zoom+delta)))
 flow.host.style.width=zoom+'%'
 const after=b.getBoundingClientRect()
 area.scrollTop+=after.top-y+(y-before.top)*after.height/before.height
 area.scrollLeft+=after.left-x+(x-before.left)*after.width/before.width
 if($('#zoom243'))$('#zoom243').textContent=zoom+'%'
 if(openDocs.has(flow.id))openDocs.get(flow.id).zoom=zoom
 sharpen243(flow)
}
window.addEventListener('wheel',e=>{
 if(!e.ctrlKey)return
 e.preventDefault()
 if(!reading||!flow||dlg.open||!e.deltaY)return
 const delta=(e.deltaMode?Math.sign(e.deltaY)*100:e.deltaY)
 zoom243(-Math.sign(delta)*Math.max(1,Math.min(12,Math.round(Math.abs(delta)/9))),e.clientX,e.clientY)
},{capture:true,passive:false})
window.addEventListener('keydown',e=>{
 if(e.key==='Escape')closePeek243()
 if(!(e.ctrlKey||(macOS&&e.metaKey))||e.altKey||e.key.toLowerCase()!=='f')return
 e.preventDefault();e.stopPropagation()
 if(dlg.open){
  const input=dlg.querySelector('#term,input[type=search],input:not([type])')
  if(input){input.focus();input.select()}
  return
 }
 if(reading&&flow)findInside()
 else{q.focus();q.select()}
},true)
function findInside(){
 if(!flow)return
 const s=flow
 modal('<h3>文内查找</h3><form id=inside class=row><input id=term class=grow required maxlength=256 placeholder="搜索本篇全文，显示命中位置"><button class=primary>查找</button></form><p class=muted>回车定位第一处，使用命中栏上下箭头逐个浏览。</p>'+(rules242().length?'<button id=restoreSearch243>恢复文献库搜索结果</button>':''))
 const t=$('#term')
 t.value=getSelection().toString().trim().slice(0,256)||s.query243||''
 t.focus();t.select()
 function find(rules,first){
  dlg.close()
  if(flow!==s)return
  let b=$('#openHits')
  if(!b){
   b=document.createElement('button');b.id='openHits';b.onclick=toggleHits;$('#readerTitle').before(b)
  }
  b.textContent='收起命中';main.classList.add('hitsOpen');layout()
  s.focusHit=s.awaitHit=null;s.noteOrd=new Map();s.found=[]
  for(const page of s.mounted)drawMatches(s,page)
  loadHits(s,rules,first)
 }
 $('#inside').onsubmit=e=>{e.preventDefault();if(t.value.trim()){s.query243=t.value.trim();find([['全文',s.query243]],true)}}
 if($('#restoreSearch243'))$('#restoreSearch243').onclick=()=>find(rules242(),false)
}
let peekTimer243,peekSerial243=0
function closePeek243(){
 clearTimeout(peekTimer243);peekSerial243++
 document.getElementById('pagePeek243')?.remove()
}
function leavePeek243(){
 clearTimeout(peekTimer243)
 peekTimer243=setTimeout(()=>{if(!$('#pagePeek243')?.dataset.pinned)closePeek243()},360)
}
async function target243(doc,destination){
 const d=typeof destination==='string'?await doc.getDestination(destination):destination
 if(!Array.isArray(d)||!d.length)return
 const n=(typeof d[0]==='number'?d[0]:await doc.getPageIndex(d[0]))+1
 if(n<1||n>doc.numPages)return
 const page=await doc.getPage(n)
 const v=page.getViewport({scale:1})
 let top=d[1]?.name==='XYZ'?d[3]:['FitH','FitBH'].includes(d[1]?.name)?d[2]:null
 const y=Number.isFinite(top)?Math.min(1,Math.max(0,v.convertToViewportPoint(0,top)[1]/v.height)):0
 return {n,y}
}
function links243(state,box,data){
 const {doc,links,v}=data
 if(!doc||!links)return
 for(const item of links){
  if(!item.dest||item.subtype!=='Link'||!item.rect)continue
  const [a,b,c,d]=v.convertToViewportRectangle(item.rect)
  if(Math.abs(a-c)*Math.abs(b-d)>v.width*v.height*.25)continue
  const link=document.createElement('button')
  link.className='pdfDest243';link.type='button'
  link.setAttribute('aria-label','预览文内链接')
  link.style.cssText='left:'+Math.min(a,c)/v.width*100+'%;top:'+Math.min(b,d)/v.height*100+'%;width:'+Math.abs(a-c)/v.width*100+'%;height:'+Math.abs(b-d)/v.height*100+'%'
  const open=async(pin=false)=>{
   const seq=peekSerial243
   try{
    const target=await target243(doc,item.dest)
    if(!target||flow!==state||!link.isConnected||peekSerial243!==seq)return
    peek243(target.n,target.y,link,pin)
   }catch{if(pin)say('此链接无法定位，请使用跨页预览输入页码')}
  }
  link.onmouseenter=()=>{if(!$('#pagePeek243')?.dataset.pinned){clearTimeout(peekTimer243);peekTimer243=setTimeout(()=>open(),270)}}
  link.onmouseleave=leavePeek243;link.onclick=e=>{e.stopPropagation();open(true)}
  box.append(link)
 }
}
async function peek243(n=pg+1,y=0,anchor=null,pin=true){
 const state=flow
 if(!state)return
 closePeek243()
 const el=document.createElement('div');el.id='pagePeek243'
 if(pin)el.dataset.pinned='true'
 el.innerHTML='<div class=row><b class=grow>跨页预览</b><button title="上一页">‹</button><input aria-label="预览页码" type=number min=1 max="'+state.pages.length+'"><button title="下一页">›</button><button id=peekJump>跳转</button><button id=peekClose aria-label="关闭预览">×</button></div><div id=peekView></div>'
 document.body.append(el)
 const pos=anchor?.getBoundingClientRect(),rect=area.getBoundingClientRect()
 const x=pos?(pos.right+el.offsetWidth+14<innerWidth?pos.right+10:pos.left-el.offsetWidth-10):rect.right-el.offsetWidth-15
 const h=el.offsetHeight
 el.style.left=Math.max(8,Math.min(innerWidth-el.offsetWidth-8,x))+'px'
 el.style.top=Math.max(8,Math.min(innerHeight-h-8,pos?pos.top-40:rect.top+70))+'px'
 el.onmouseenter=()=>clearTimeout(peekTimer243);el.onmouseleave=leavePeek243;el.onpointerdown=()=>el.dataset.pinned='true'
 const field=el.querySelector('input'),view=$('#peekView'),buttons=el.querySelectorAll('button')
 async function paint(number,percent=0){
  const seq=++peekSerial243
  n=Math.max(1,Math.min(Math.floor(Number(number))||1,state.pages.length));y=percent
  field.value=n;buttons[0].disabled=n<=1;buttons[1].disabled=n>=state.pages.length
  view.textContent='正在加载…'
  try{
   const doc=await activeDoc.task.promise,page=await doc.getPage(n),v=page.getViewport({scale:1})
   const viewport=page.getViewport({scale:Math.min(Math.max(1,view.clientWidth*devicePixelRatio*1.4/v.width),Math.sqrt(4200000/v.width/v.height))})
   const c=document.createElement('canvas');c.width=Math.ceil(viewport.width);c.height=Math.ceil(viewport.height)
   await page.render({canvasContext:c.getContext('2d'),viewport}).promise
   if(seq!==peekSerial243||state!==flow)return
   view.replaceChildren(c);view.scrollTop=y*c.clientHeight-36
   if(y){let mark=document.createElement('div');mark.style.top=y*c.clientHeight+'px';view.append(mark)}
  }catch{
   if(seq!==peekSerial243||!el.isConnected)return
   try{const img=new Image();img.src='data:image/png;base64,'+(await api('page',{id:state.id,page:n})).image;await img.decode();if(seq===peekSerial243)view.replaceChildren(img)}
   catch{view.textContent='此页无法预览'}
  }
 }
 field.onchange=()=>paint(field.value);field.onkeydown=e=>{if(e.key==='Enter')paint(field.value)}
 buttons[0].onclick=()=>paint(n-1);buttons[1].onclick=()=>paint(n+1);$('#peekClose').onclick=closePeek243
 $('#peekJump').onclick=()=>{closePeek243();goPage(n);area.scrollTop+=Math.max(0,getBox(n).offsetHeight*y-35)}
 await paint(n,y)
}
