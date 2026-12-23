/** Cordis companion for DeepSeek Harness. Does not inject model messages. */
import {spawn} from 'node:child_process'
import {createHash} from 'node:crypto'
export const name='literature-king-final'
const plain=m=>Array.isArray(m?.content)?m.content.filter(b=>b.type==='text').map(b=>b.text).join('\n'):''
export function observe(send,project){
  const live=new WeakMap()
  return (session,event)=>{
    if(!session?.id||session.parent||session.parentId)return
    const d=event.data
    if(event.type==='turn/start'){
      live.set(session,{question:'',final:'',turn:d.turn,project})
      return
    }
    const x=live.get(session)
    if(!x)return
    if(event.type==='user/message'&&d.source?.kind==='user'){
      x.question=plain(d);x.final=''
    }
    if(event.type==='assistant/message'){
      const text=plain(d.message)
      if(text.trim())x.final=text
      if(d.message?.content?.some(c=>c.type==='tool_use'||c.type==='tool-call'))x.final=''
    }
    if(event.type==='tool/call')x.final=''
    if(event.type==='tool/call'&&d.name?.endsWith('literature_king__record_citations')){
      // Use the MCP batch to avoid duplicating a final answer. Respect an explicit destination.
      try{
        const j=JSON.parse(d.arguments)
        if(typeof j.batch!=='string'||!j.batch||x.batch&&x.batch!==j.batch)x.skip=true
        x.batch=j.batch
        if(j.project_name!==project)x.skip=true
      }catch{x.skip=true}
    }
    if(event.type!=='turn/end')return
    live.delete(session)
    if(x.skip||x.turn!==d.turn||d.reason?.kind!=='completed'||!x.question||!x.final)return
    if(!/10\.\d{4,9}\/|pmid|arxiv|pmc\d|pubmed\.ncbi/i.test(x.final))return
    const batch=x.batch||createHash('sha256').update(JSON.stringify([session.id,x.turn])).digest('hex')
    return send({batch,question:x.question.slice(0,6000),final:x.final.slice(-180000),completed:true,project})
  }
}
export function apply(ctx,config){
  if(!config?.project||!config?.command||!Array.isArray(config.args))throw Error('Configure a project and the LiteratureKing command first')
  const pending=new Set()
  const run=observe(data=>{
    const task=new Promise(done=>{
      const child=spawn(config.command,config.args,{windowsHide:true,shell:false,stdio:['pipe','pipe','ignore'],timeout:300000})
      let out=''
      child.stdout.setEncoding('utf8').on('data',s=>{if(out.length<4096)out+=s})
      child.stdin.on('error',()=>{})
      child.on('error',()=>done('launch failed'))
      child.on('close',()=>{try{
        const r=JSON.parse(out)
        done([r.status,'new',r.new||0,'events',r.events||0,'failed',r.failed||0].join(' '))
      }catch{done('check local library')}})
      child.stdin.end(JSON.stringify(data))
    }).then(s=>ctx.logger?.info?.('LiteratureKing '+s))
    pending.add(task);task.finally(()=>pending.delete(task))
  },config.project)
  ctx.on('session/event',run)
  ctx.on('session/flush',async()=>{await Promise.allSettled([...pending])})
}
