import assert from 'node:assert/strict'
import {applicant} from './hra-applicant.mjs'
import {next} from './hra-next.mjs'
import {plan} from './hra-flow.mjs'
import template from './hra-blank.json' with {type:'json'}
const a=applicant(),b=applicant(),ta={},tb={},date='2026-12-13'
const ready={authenticated:true,available:true,existing:'none',visible:['housing']}
a.bind(ta,true);b.bind(tb,true)
assert.equal(a.setup(ta,{account:false}).step,'applicant-register')
assert.equal(a.setup(ta,{account:true}).step,'secure-login')
assert.equal(a.setup(ta,{loggedIn:true}).step,'ask-inline')
assert.equal(b.setup(tb,{loggedIn:true,prior:true}).step,'private-case-match')
a.setup(ta,{loggedIn:true,prior:false});b.setup(tb,{loggedIn:true,linked:true})
assert.throws(()=>a.snapshot(tb))
assert.throws(()=>a.bind(tb,true))
for(const id of Object.keys(template.routes)){
 const p=plan(template,id,date)
 assert.deepEqual(p.defaults,{})
 assert.deepEqual(p.route.screens,[])
 assert.equal(p.route.evidence,undefined)
}
assert.equal(next('cash',ready,date).step,'ask-inline')
a.answer(ta,'housing','Test apartment',date)
assert.equal(a.step(ta,'cash',ready,date).suggestions.housing,'Test apartment')
assert.equal(b.step(tb,'cash',ready,date).step,'ask-inline')
assert.equal(b.step(tb,'storage',ready,date).step,'verify-pending-or-standalone-route')
assert.equal(b.step(tb,'cash',{...ready,existing:'filed'},date).step,'track-proof-and-notices')
assert.deepEqual(b.snapshot(tb).tracking,{notices:[],requests:[],events:[]})
a.clear();assert.throws(()=>a.snapshot(ta))
a.bind(tb,true);assert.deepEqual(a.snapshot(tb).data.answers,{})
console.log('Fresh profile checks passed')
