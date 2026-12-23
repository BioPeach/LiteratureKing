'use strict';
let mdEngine243
function parser243(){
 if(mdEngine243)return mdEngine243
 const md=window.markdownit({html:false,linkify:false,breaks:true,typographer:false,maxNesting:30})
 // Keep external content inert. Only the local math renderer may produce formula HTML.
 md.renderer.rules.image=(tokens,i)=>'<span class=mdAlt>'+esc(tokens[i].content||'图片')+'</span>'
 md.renderer.rules.link_open=()=>'<span class=mdLink>'
 md.renderer.rules.link_close=()=>'</span>'
 md.inline.ruler.before('escape','math243',(state,silent)=>{
  const s=state.src,pos=state.pos
  let delim=['$$','\\[','\\(','$'].find(k=>s.startsWith(k,pos))
  if(!delim)return false
  const end=({'\\[':'\\]','\\(':'\\)'})[delim]||delim
  let start=pos+delim.length
  if(delim==='$'&&/\s/.test(s[start]))return false
  let n=s.indexOf(end,start)
  while(n>=0&&s[n-1]==='\\')n=s.indexOf(end,n+end.length)
  if(n<=start||n+end.length>state.posMax)return false
  if(delim==='$'&&(/\s/.test(s[n-1])||/\d/.test(s[n+1])))return false
  if(!silent){
   let t=state.push('math243','math',0)
   t.content=s.slice(start,n);t.block=delim==='$$'||delim==='\\['
  }
  state.pos=n+end.length
  return true
 })
 md.renderer.rules.math243=(tokens,i)=>{
  const t=tokens[i]
  try{
   if(t.content.length>8192)throw Error()
   return katex.renderToString(t.content,{displayMode:t.block,throwOnError:true,trust:false,maxExpand:500,maxSize:24,strict:'ignore'})
  }catch{return '<code class=badFormula title="请检查公式">'+esc(t.content)+'</code>'}
 }
 return mdEngine243=md
}
function markdown243(which){
 const box=$('#note'),id=current.id
 if(!box)return
 const blocks=[...box.querySelectorAll('pre[data-lk-md]')]
 let target=which||blocks.at(-1)
 const simple=[...box.querySelectorAll('*')].every(el=>['BR','DIV','P'].includes(el.tagName)&&!el.attributes.length)
 const initial=target?target.textContent:simple?box.innerText:''
 const mixed=target?box.childNodes.length>1:!simple
 modal('<div id=md243><div class=row><h2 class=grow>Markdown 笔记</h2><small id=mdState>自动保存</small><button id=mdFile>导出 .md</button><button class=primary id=mdDone>完成</button></div><div class=mdCommands><button data-code="0">标题</button><button data-code="1"><b>粗体</b></button><button data-code="2">列表</button><button data-code="3">引用</button><button data-code="4">表格</button><button data-code="5">行内公式</button><button data-code="6">独立公式</button><button data-code="7">代码</button></div><div class=mdGrid><div><b>编辑</b><textarea id=mdSource aria-label="Markdown 源码" spellcheck=false></textarea></div><div><b>实时预览</b><div id=mdPreview></div></div></div><small>'+(mixed?'只编辑 Markdown 段，原有 Word、PPT 和富文本内容保留。':'支持 $…$ 和 $$…$$ 公式。')+'　双击笔记中的 Markdown 段可再次编辑。</small></div>')
 const input=$('#mdSource'),prev=$('#mdPreview'),status=$('#mdState')
 input.value=initial
 let timer243,draw,rev=0,dirty=false
 function show(){try{prev.innerHTML=parser243().render(input.value)||'<p class=muted>预览会随输入更新</p>'}catch{prev.textContent=input.value}}
 async function persist(){
  clearTimeout(timer243)
  if(!dirty)return
  if(!box.isConnected||current?.id!==id){status.textContent='文献已切换，请导出';return}
  dirty=false
  const v=rev
  if(!target){
   target=document.createElement('pre');target.dataset.lkMd='1'
   if(simple)box.replaceChildren(target);else box.append(target)
  }
  target.textContent=input.value
  if(!input.value){target.remove();target=null}
  box.oninput()
  await pending
  if(v===rev)status.textContent=$('#saved')?.textContent||'请检查保存状态'
 }
 function change(){
  dirty=true;rev++;status.textContent='编辑中'
  cancelAnimationFrame(draw);draw=requestAnimationFrame(show)
  clearTimeout(timer243);timer243=setTimeout(persist,350)
 }
 input.oninput=change
 const commands=[['## ','','标题'],['**','**','重点'],['- ','','要点'],['> ','','引文'],['\n| 项目 | 结果 |\n| --- | --- |\n| ',' |  |\n','内容'],['$','$','x^2'],['\n$$\n','\n$$\n','\\frac{a}{b}'],['\n~~~\n','\n~~~\n','代码']]
 for(const b of dlg.querySelectorAll('[data-code]'))b.onclick=()=>{
  const [a,z,d]=commands[+b.dataset.code],p=input.selectionStart,q=input.selectionEnd,t=input.value.slice(p,q)||d
  input.setRangeText(a+t+z,p,q,'end');input.focus();input.setSelectionRange(p+a.length,p+a.length+t.length);change()
 }
 input.onkeydown=e=>{if(e.ctrlKey&&e.key.toLowerCase()==='s'){e.preventDefault();persist()}}
 $('#mdFile').onclick=()=>download(input.value,'LiteratureKing-'+id+'.md')
 $('#mdDone').onclick=async()=>{await persist();await pending;if(!$('#saved')?.textContent.includes('未保存'))dlg.close()}
 dlg.addEventListener('close',()=>{cancelAnimationFrame(draw);persist()},{once:true})
 show();input.focus();input.selectionStart=input.selectionEnd=input.value.length
}
