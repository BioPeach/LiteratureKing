import assert from 'node:assert/strict'
import {observe} from '../Sources/assets243/harness250.mjs'

const received = []
const record = observe(obj=>received.push(obj), 'Public')
const main={id:'self'}, second={id:'other'}
function emit(session,type,data){record(session,{type,data})}
function prompt(session,turn) {
  emit(session,'turn/start',{turn})
  emit(session,'user/message',{source:{kind:'user'},content:[{type:'text',text:'Find papers'}]})
}
function answer(session, text){
  emit(session,'assistant/message',{message:{content:[{type:'text',text}]}})
}
function end(session,turn,kind='completed'){emit(session,'turn/end',{turn,reason:{kind}})}
const text='References\n1. DOI 10.9999/example'
prompt(main,1)
answer(main,text)
end(main,1,'aborted')
prompt(main,2)
answer(main,text)
emit(main,'tool/call',{name:'library_search'})
end(main,2)
const child={id:'agent',parent:main}
prompt(child,1)
answer(child,text)
end(child,1)
assert.equal(received.length,0)
prompt(main,3)
prompt(second,3)
emit(main,'tool/call',{name:'mcp__literature_king__record_citations',arguments:JSON.stringify({batch:'retry',project_name:'Public'})})
answer(second,text)
answer(main,text)
end(main,3)
end(second,3)
assert.equal(received.length,2)
assert.equal(received[0].batch,'retry')
assert.equal(received[0].project,'Public')
assert.notEqual(received[1].batch,received[0].batch)
prompt(main,4)
emit(main,'tool/call',{name:'mcp__literature_king__record_citations',arguments:JSON.stringify({batch:'different',project_name:'Other'})})
answer(main,text)
end(main,4)
assert.equal(received.length,2)
console.log('Harness completion filters, concurrency and MCP batch reuse passed.')
