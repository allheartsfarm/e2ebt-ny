import assert from 'node:assert/strict'
import data from './hra-blank.json' with {type:'json'}
import {plan,record,learn} from './hra-flow.mjs'
import {next} from './hra-next.mjs'
import {screen} from './hra-screen.mjs'
const date='2026-12-14'
assert.deepEqual(data.answers,{})
assert.deepEqual(data.history,[])
for(const [id,route] of Object.entries(data.routes)){
  const result=plan(data,id,date)
  assert(result.questions.length<=3)
  assert(result.questions.every(q=>q.title))
  assert.deepEqual(result.defaults,{})
  assert(route.groups.every(g=>Array.isArray(data.groups[g])))
  assert(next(id).step)
}
assert.throws(()=>record(data,'signature','test',date,'synthetic'))
assert.throws(()=>record(data,'unknown','test',date,'synthetic'))
const learned=learn(data,'snap','Synthetic screen',[{id:'testSSN',title:'SSN'}],date)
assert(plan(learned,'snap',date).manual.includes('testSSN'))
assert.equal(screen('snap',{heading:'Log in',fields:[]},{},date,data).step,'secure-login')
assert.equal(screen('snap',{heading:'Page',fields:[{title:'SSN',type:'text'}]},{authenticated:true,existing:'none',available:true},date,data).step,'review-controls-privately')
console.log(Object.keys(data.routes).length+' blank routes checked')
