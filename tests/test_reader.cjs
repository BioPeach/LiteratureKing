// Adapted from Yeeast1, LiteratureKing #9.
// Run from the patched repository root with Node.js 18+.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const html = fs.readFileSync(require('node:path').join(__dirname,'../Sources/ui.html'),'utf8')
const begin = html.indexOf('function lkTypeset(')
const end = html.indexOf('let lkGeometry=',begin)
assert(begin >= 0 && end > begin, 'Reader functions missing')
const ctx = {
 pdfModule:{Util:{transform:(_,m)=>m}},
 document:{createTextNode:s=>s,createElement:tag=>({tag})}
}
vm.runInNewContext(html.slice(begin,end),ctx)
const run=(str,x,y,h,width)=>({str,transform:[h,0,0,h,x,y],width})
function layout(items,mode='auto'){
 const {blocks,two}=ctx.lkLayout({items},{width:600,height:800},mode)
 let strings=blocks.map(b=>{
  const output=[]
  ctx.lkTypeset({append:n=>output.push(typeof n==='string'?n:'<'+n.tag+'>'+n.textContent+'</'+n.tag+'>')},b.s)
  return output.join('')
 })
 return {text:strings.join('\n'),two}
}
const items=[]
for(let i=0;i<6;i++)for(const x of [30,320])
 items.push(run((x===30?'LEFT':'RIGHT')+' example sentence '+i,x,90+i*13,10,240))
const result=layout(items)
assert.equal(result.two,true)
assert.match(result.text,/LEFT example sentence 5[\s\S]*RIGHT example sentence 0/)
assert.equal(layout(items,'one').two,false)
assert.equal(layout(items,'two').two,true)
assert.equal(layout([]).text,'')
assert.equal(layout([run('Expression',10,100,10,65),run('14,15',75,96,6,15),run('.',90,100,10,2)]).text,'Expression<sup>14,15</sup>.')
assert.equal(layout([run('CO',10,100,10,15),run('2',25,102,7,4)]).text,'CO<sub>2</sub>')
assert.equal(layout([run('n = ',10,100,10,20),run('2026',30,100,10,22)]).text,'n = 2026')
assert.equal(layout([run('x',10,100,10,5),run('2',15,96,7,4)]).text,'x<sup>2</sup>')
console.log('Reader layout tests OK')
