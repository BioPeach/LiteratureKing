'use strict';
const cslStyles={ama:'AMA 11',apa:'APA 7',mla:'MLA 9',nlm:'NLM',gb:'GB/T 7714—2015',vancouver:'Vancouver · Elsevier',harvard:'Harvard',ieee:'IEEE',nature:'Nature'}
const fileFormats={nbib:['PubMed · NBIB','nbib'],medline:['PubMed · 标签文本','txt'],summary:['Summary · 题录','txt'],abstract:['Abstract · 含摘要','txt'],pmid:['PMID 列表','txt'],csv:['CSV · 表格','csv'],ris:['RIS · Zotero / EndNote','ris'],bib:['BibTeX','bib'],endnote:['EndNote Tagged','enw'],json:['CSL-JSON','json']}
const styles243=new Map()
function sourceFile(name){
 if(!styles243.has(name))styles243.set(name,fetch('assets243/'+name+'.xml').then(r=>{if(!r.ok)throw Error('本地样式文件缺失');return r.text()}))
 return styles243.get(name)
}
async function bibliography(records,format){
 const key=cslStyles[format]?format:'nlm'
 const [style,en,zh,gb]=await Promise.all([key,'locale-en','locale-zh','locale-gb'].map(sourceFile))
 const data=new Map(records.map(r=>[r.id,r]))
 const engine=new CSL.Engine({retrieveLocale:k=>k.startsWith('zh')?zh:k==='en-GB'?gb:en,retrieveItem:id=>data.get(String(id))},style)
 engine.setOutputFormat('text')
 engine.updateItems([...data.keys()])
 const [meta,lines]=engine.makeBibliography()
 return lines.map((line,i)=>{
  const r=data.get(String(meta.entry_ids[i][0]))
  let s=line.trim()
  if(records.length===1)s=s.replace(/^(?:\[\d+\]|\d+\.|\(\d+\))\s+/,'')
  if(format==='summary'||format==='abstract'){
   if(r.PMID&&!s.includes('PMID'))s+=' PMID: '+r.PMID+'.'
   if(r.PMCID&&!s.includes('PMCID'))s+=' PMCID: '+r.PMCID+'.'
   if(format==='abstract'&&r.abstract)s+='\n\n'+r.abstract
  }
  return s
 }).join('\n\n')
}
async function copy243(t){
 if(!t)return
 try{await navigator.clipboard.writeText(t)}
 catch(e){
  const box=document.createElement('textarea')
  box.value=t;dlg.append(box);box.select()
  const ok=document.execCommand('copy');box.remove()
  if(!ok)throw Error('请选中预览内容手动复制')
 }
}
function quotePanel(initial='single',format='ama'){
 const checked=selected(),one=current&&!current.trash?[current.id]:[]
 const usable=!['回收站','足迹','入库中心'].includes(scope)&&document.querySelector('.sel')
 const page=usable?rows.slice(0,40).map(r=>r.id):[]
 const choices={...(one.length?{single:'当前文献'}:{}),...(checked.length?{checked:'勾选的 '+checked.length+' 篇'}:{}),...(page.length?{page:'本页 '+page.length+' 篇',results:'全部筛选结果'}:{}),all:'全部文献'}
 const opts=obj=>Object.entries(obj).map(([k,v])=>'<option value="'+k+'">'+esc(v)+'</option>').join('')
 modal('<section class="tools243" id=quote243><h2>导出引用</h2><div class=split243><label>文献范围<select id=range243>'+opts(choices)+'</select></label><label>引用样式或文件格式<select id=format243><optgroup label="参考文献">'+opts(cslStyles)+'</optgroup><optgroup label="数据交换">'+opts(Object.fromEntries(Object.entries(fileFormats).map(([k,v])=>[k,v[0]])))+'</optgroup></select></label></div><label>未分栏的西文姓名<select id=names243><option value=auto>自动识别 · 可在下方核对</option><option value=given>名在前，姓在后</option><option value=family>姓在前，名在后</option><option value=literal>照录原文</option></select></label><textarea id=out243 readonly aria-label="引用预览" spellcheck=false></textarea><p class=muted id=warnings243 role=status></p><div class=row><span class=grow id=count243></span><button id=copy243>复制</button><button class=primary id=save243>保存文件</button></div></section>')
 const pick=$('#range243'),style=$('#format243'),out=$('#out243'),save=$('#save243'),copy=$('#copy243'),status=$('#count243'),names=$('#names243'),warning=$('#warnings243')
 pick.value=choices[initial]?initial:(checked.length?'checked':page.length?'page':'all');style.value=format
 let seq=0,cache,cacheKey
 async function preview(){
  const v=++seq,s=pick.value,f=style.value,ext=fileFormats[f]?.[1]||'txt'
  const actual=cslStyles[f]||['summary','abstract','json'].includes(f)?'csl':f
  const key=[s,actual,names.value].join('/')
  save.disabled=copy.disabled=true;out.value='';status.textContent='正在生成…';warning.textContent=''
  try{
   const r=key===cacheKey?cache:await api('citations243',{scope:s,format:actual,order:names.value,ids:{single:one,checked,page}[s],search:{scope,q:query,field:filter,advanced,sort:ordering}})
   if(v!==seq||!out.isConnected)return
   cache=r;cacheKey=key
   const t=actual!=='csl'?r.text:f==='json'?JSON.stringify(r.records,null,2):await bibliography(r.records,f)
   if(v!==seq||!out.isConnected)return
   out.value=t;status.textContent=r.count+' 篇 · .'+ext
   warning.textContent=[r.incomplete?'有 '+r.incomplete+' 篇缺作者或年份':'',r.noPmid&&['nbib','medline','pmid'].includes(f)?r.noPmid+' 篇无 PMID，'+(f==='pmid'?'已跳过':'保留其他题录字段，部分软件可能无法导入'):'',cslStyles[f]?'按本地题录排版，投稿前请核对姓名、刊名缩写和大小写。':'仅导出题录，不含私人标签、笔记、足迹和文件路径。'].filter(Boolean).join(' · ')
   save.disabled=copy.disabled=!t
   copy.onclick=async()=>{await copy243(t);copy.textContent='已复制';setTimeout(()=>copy.textContent='复制',1300)}
   save.onclick=()=>download((f==='csv'?'\uFEFF':'')+t,'LiteratureKing-'+f+'-'+r.count+'.'+ext)
  }catch(e){if(v===seq){status.textContent='无法生成';warning.textContent=e.message}}
 }
 pick.onchange=style.onchange=names.onchange=preview
 return preview()
}
