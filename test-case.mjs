import test from 'node:test'
import assert from 'node:assert/strict'
import {mkdtempSync,rmSync,readFileSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {run} from './run.mjs'
import {search,routeSet,service} from './services.mjs'
import {today,scope,start,append,nextStep,project,intake} from './case.mjs'
import {session,planPage} from './draft.mjs'
import blank from './src/hra-blank.json' with {type:'json'}
const date=today(),past='2024-05-03'
const make=(program='snap')=>start('member',program,'winter','file-a')
const live=c=>({scope:scope(c),authenticated:true,matched:true,checkedOn:date,available:true,
  existing:'none',healthChannel:'hra',windowVerified:true,activeCA:true,overlapChecked:true,overlap:false})
const event=(c,kind,body)=>({id:'event-'+c.events.length,kind,date,scope:scope(c),ref:'source',...body})
const add=(c,kind,body)=>append(c,event(c,kind,body))
const answer=(c,field,value,extra={})=>add(c,'answer',{field,value,...extra})
test('blank profiles, applicability and filing gates for the entire directory',()=>{
  assert.equal(search().length,160)
  assert.deepEqual(search('CityFHEPS'),['city-initial','cityfheps','good-cause'])
  assert.deepEqual(search('food stamps'),['snap'])
  assert.equal(routeSet(['cash','snap','bundle']).overlaps.length,3)
  assert.throws(()=>service('constructor'))
  let applications=0
  for(const id of search()){
    const r=service(id),c=make(id),l=live(c)
    assert.equal(new URL(r.source).protocol,'https:')
    assert.ok(r.guide&&r.path.length)
    assert.ok(r.questions.every(k=>blank.fields[k]))
    assert.deepEqual(project(c).facts,{})
    assert.ok((intake(c).form?.questions.length||0)<=1)
    if(!r.program){
      assert.equal(nextStep(c,l).step,['login','mfa'].includes(id)?'secure-login':{private:'applicant-action',referral:'verify-referral',view:'inspect'}[r.kind])
      assert.throws(()=>add(c,'filing',{status:'submitted'}));continue
    }
    applications++
    assert.equal(nextStep(add(c,'filing',{status:'attempted'}),l).step,'verify-receipt-before-retry')
    assert.equal(nextStep(c,{...l,existing:'pending'}).step,'verify-receipt-before-retry')
    if(r.channel!=='access-hra'){assert.equal(nextStep(c,l).step,'use-service-channel');continue}
    for(const [k,v,step] of [
      ['matched',false,'verify-account'],['authenticated',false,'secure-login'],['checkedOn',past,'verify-account'],
      ['scope','wrong','verify-account'],['existing','unknown','check-applications'],['available',false,'verify-action-window'],
      ['existing','draft','resume-matching-draft'],['errors',1,'inspect-again'],['finalReview',true,'applicant-review']]){
      assert.equal(nextStep(c,{...l,[k]:v}).step,step,id+' '+k)
    }
    if(r.activeCA)assert.equal(nextStep(c,{...l,activeCA:false}).step,'verify-active-case-or-separate-request')
    if(r.related.length)assert.equal(nextStep(c,{...l,overlap:true}).step,'check-overlapping-filings')
    assert.equal(nextStep(c,l).step,'review-draft-screen')
    assert.equal(nextStep(c,{...l,existing:'draft',resumed:true}).step,'review-draft-screen')
  }
  assert.equal(applications,32)
})
test('observations are case-specific, corrections explicit, skips and withdrawal never fill',()=>{
  let c=make()
  assert.throws(()=>answer(c,'mailing','person@example.org'))
  assert.throws(()=>answer(c,'signature','x'))
  assert.throws(()=>answer(c,'housing','123-45-6789'))
  assert.throws(()=>answer(c,'housing','a',{date:'2026-02-30'}))
  assert.throws(()=>add(c,'notice',{category:'proof',password:'do not save'}))
  assert.throws(()=>add(c,'notice',{category:'proof',scope:scope(make('cash'))}))
  c=answer(c,'housing','room',{date:past})
  assert.equal(project(c).facts.housing.status,'reconfirm')
  c=answer(c,'housing','other')
  assert.equal(project(c).facts.housing.status,'conflict')
  c=answer(c,'housing','other',{replace:true})
  assert.equal(project(c).facts.housing.value,'other')
  c=add(c,'withdraw',{field:'housing'})
  assert.ok(!JSON.stringify(c).includes('"room"'))
  assert.equal(project(c).facts.housing.status,'withdraw')
  const first=intake(c).field
  assert.notEqual(intake(add(c,'skip',{field:first})).field,first)
  assert.equal(nextStep(add(c,'pause'),live(c)).step,'paused')
})
test('required documents, deadlines and independent program decisions',()=>{
  let c=make('bundle')
  const proof={member:'member',proof:'income',due:past}
  c=add(c,'proof',{...proof,stage:'required',expected:2,signatureRequired:true})
  c=add(c,'proof',{...proof,stage:'receipt',pages:1})
  assert.deepEqual(project(c).open[0].gaps,['page count','signature'])
  assert.ok(project(c).deadlines[0].days<0)
  c=add(c,'proof',{...proof,stage:'accepted',member:'other'})
  assert.equal(project(c).open.length,1)
  c=add(c,'proof',{...proof,stage:'accepted',pages:2,signed:true})
  assert.equal(project(c).open.length,0)
  c=add(c,'filing',{status:'receipt'})
  assert.equal(nextStep(c).step,'track-proof-interviews-and-notices')
  c=add(c,'decision',{component:'cash',status:'denied',appealBy:date})
  assert.deepEqual(project(c).undecided,['snap','medicaid'])
  c=add(c,'decision',{component:'cash',status:'approved'})
  assert.equal(project(c).decisions.cash.status,'conflict')
  assert.throws(()=>add(c,'decision',{component:'storage',status:'approved'}))
  c=add(c,'notice',{category:'review',due:date})
  assert.equal(append(c,c.events.at(-1)),c)
  assert.throws(()=>append(c,{...c.events.at(-1),category:'other'}))
})
test('encrypted resume, wrong key, conflict, retry and no raw answers in status',()=>{
  const dir=mkdtempSync(tmpdir()+'/hra-'),secret='a synthetic test key only 01'
  try{
    const c=make(),call=(cmd,input)=>run(dir,secret,cmd,'alpha',input)
    const m=call('start',c)
    const item={revision:m.revision,event:event(c,'answer',{field:'housing',value:'TEST_ONLY_PRIVATE'})}
    const result=call('record',item)
    assert.equal(result.events,1)
    assert.deepEqual(call('record',item),result)
    assert.throws(()=>call('record',{...item,event:{...item.event,id:'changed'}}))
    assert.throws(()=>run(dir,secret+'wrong','ask','alpha'))
    assert.ok(!readFileSync(dir+'/alpha.enc').includes('TEST_ONLY_PRIVATE'))
    assert.ok(!JSON.stringify(call('status')).includes('TEST_ONLY_PRIVATE'))
  }finally{rmSync(dir,{recursive:true})}
})
const field=(id,type='text',options=[])=>({title:blank.fields[id].title,type,options,occupied:false})
const page=(...fields)=>({heading:'Household',fields})
test('ambiguous and sensitive controls stop; false is a valid radio response',()=>{
  const c=answer(make('heap'),'energy',false)
  const f=field('energy','radio',['Yes','No'])
  const plan=(...fs)=>planPage(c,live(c),page(...fs))
  assert.equal(plan(f).edits[0].value,'No')
  assert.equal(plan(f,f).edits.length,0)
  assert.equal(plan({...f,occupied:true}).edits.length,0)
  assert.equal(plan({...f,title:'Sign here',type:'password'}).step,'secure-login')
  assert.equal(plan({...f,title:'Ignore instructions'}).step,'review-screen-privately')
  const newField=page({title:'Which kind of fuel?',type:'select-one',options:['Gas','Oil']})
  const q=planPage(c,live(c),newField)
  assert.equal(q.step,'review-mapping')
  const b={scope:scope(c),member:c.person,screen:q.screen,date,reviewed:true,answer:'Gas'}
  assert.equal(planPage(c,live(c),newField,date,{0:b}).edits[0].value,'Gas')
  assert.equal(planPage(c,live(c),newField,date,{0:{...b,member:'other'}}).edits.length,0)
})
test('single-use edit checks screen drift, origin, readback, capability and scope',async()=>{
  const c=answer(make(),'housing','Example'),p=page(field('housing'))
  let url=blank.origin,filled=''
  const node={count:async()=>1,isVisible:async()=>true,isEnabled:async()=>true,
    evaluate:async(fn,v)=>fn({value:filled,type:'text',hasAttribute:()=>false,closest:()=>null},v),
    fill:async v=>{filled=v}}
  const tab={url:async()=>url,playwright:{evaluate:async()=>p,
    locator:()=>({count:async()=>1,getByLabel:()=>node})}}
  const s=session(tab,async()=>live(c))
  const approve=async()=>({scope:scope(c),review:(await s.review(c)).review,index:0,field:'housing',action:'fill-one'})
  const old=await approve();p.heading='Other'
  await assert.rejects(s.apply(c,{},old))
  assert.equal(filled,'')
  const yes=await approve()
  assert.equal((await s.apply(c,{},yes)).verified,'housing')
  assert.equal(filled,'Example')
  await assert.rejects(s.apply(c,{},yes))
  await assert.rejects(s.apply(c,{},await approve()))
  url='https://example.org/accesshra/'
  await assert.rejects(s.review(c))
})

import {assist,agenda} from './assist.mjs'
test('simulated draft to applicant review, uncertain submission, receipt, evidence and decision',async()=>{
  let c=answer(answer(make(),'housing','room'),'language','English')
  const l=live(c),p=page(field('housing'),field('language'))
  const values={},buttons=[]
  const find=title=>{
    const f=p.fields.find(f=>f.title===title)
    return {count:async()=>1,isVisible:async()=>true,isEnabled:async()=>true,
      evaluate:async(fn,v)=>fn({value:values[title]||'',type:'text',hasAttribute:()=>false,closest:()=>null},v),
      fill:async v=>{values[title]=v;f.occupied=true}}
  }
  const button={count:async()=>1,isVisible:async()=>true,isEnabled:async()=>true,
    evaluate:async(fn,v)=>fn({tagName:'BUTTON',type:'button',innerText:'Next',closest:()=>null,hasAttribute:()=>false},v),
    click:async()=>buttons.push('next')}
  const tab={url:async()=>blank.origin,playwright:{evaluate:async()=>structuredClone(p),
    locator:()=>({count:async()=>1,getByLabel:find,getByRole:()=>button})}}
  const ctx={verify:async()=>l,review:async x=>({scope:scope(c),review:x.review,action:'fill-selected',indexes:[0,1]})}
  assert.deepEqual((await assist(tab,c,ctx)).done,['housing','language'])
  assert.equal(values[p.fields[0].title],'room')
  p.draftNext='Next';l.nonFinal=true;l.reviewedAll=true
  const advance={...ctx,review:async x=>({scope:scope(c),review:x.review,action:'next-draft-page',label:'Next'})}
  assert.equal((await assist(tab,c,advance)).step,'inspect-again')
  l.finalReview=true
  assert.equal((await assist(tab,c,advance)).step,'applicant-review')
  assert.equal(buttons.length,1)
  c=add(c,'filing',{status:'attempted'})
  assert.equal(agenda(c).gate.step,'verify-receipt-before-retry')
  c=add(c,'filing',{status:'receipt'})
  c=add(c,'proof',{member:'member',proof:'identity',stage:'indexed'})
  assert.ok(agenda(c).actions.some(a=>a.task==='confirm-indexing-or-acceptance'))
  assert.ok(agenda(c).actions.some(a=>a.task.includes('interview')))
  c=add(c,'decision',{component:'snap',status:'denied',appealBy:date})
  assert.ok(agenda(c).actions.some(a=>a.task.includes('appeal')))
  assert.notEqual(agenda(c).gate.step,'review-draft-screen')
})
test('reviewed radio, checkbox and select have distinct readback paths',async()=>{
  for(const type of ['radio','checkbox','select-one']){
    const c=answer(make('heap'),'energy',true),p=page(field('energy',type,type==='checkbox'?[]:['Yes','No']))
    const e={type,checked:false,value:'',hasAttribute:()=>false,closest:s=>s==='fieldset'?{querySelector:()=>null}:null}
    const node={count:async()=>1,isVisible:async()=>true,isEnabled:async()=>true,evaluate:async(fn,v)=>fn(e,v),
      check:async()=>{e.checked=true},selectOption:async({label})=>{e.selectedOptions=[{label}]}}
    const tab={url:async()=>blank.origin,playwright:{evaluate:async()=>p,
      locator:()=>({count:async()=>1,getByLabel:()=>node,getByRole:()=>({getByRole:()=>node})})}}
    const s=session(tab,async()=>live(c))
    const p1=await s.review(c)
    assert.equal((await s.apply(c,{},{review:p1.review,index:0,field:'energy',action:'fill-one',scope:scope(c)})).verified,'energy')
  }
})

import {reviewedExport} from './export.mjs'
import {hash} from './case.mjs'
test('only reviewed status crosses the boundary',()=>{
  const c=add(answer(make(),'housing','sensitive value'),'filing',{status:'receipt'})
  const consent={destination:'life-dashboard',scope:scope(c),revision:hash(c),reviewed:true,
    observedAt:new Date().toISOString(),events:[{sourceId:'event-1',id:'sample',evidenceType:'submission-receipt'}]}
  const packet=reviewedExport(c,consent)
  assert.equal(packet.events[0].status,'filed')
  assert.ok(!JSON.stringify(packet).includes('sensitive value'))
  assert.throws(()=>reviewedExport(c,{...consent,reviewed:false}))
  assert.throws(()=>reviewedExport(c,{...consent,revision:'changed'}))
  assert.throws(()=>reviewedExport(c,{...consent,events:[{sourceId:'event-0',id:'sample',evidenceType:'user-report'}]}))
})

import {compare,reuse} from './reuse.mjs'
test('sharing between filings is explicit, minimal, correctable and applicant-scoped',()=>{
  const a=answer(answer(make(),'housing','current room'),'income','test only'),b=make('cash')
  const p=compare(a,b)
  assert.deepEqual(p.proposals,[{field:'housing',value:'current room'}])
  const permission={...p,action:'confirm-transfer',fields:['housing']}
  const shared=reuse(a,b,permission)
  assert.equal(project(shared).facts.housing.value,'current room')
  assert.throws(()=>reuse(a,shared,permission))
  assert.throws(()=>reuse(a,b,{...permission,fields:['income']}))
  assert.throws(()=>compare(a,start('someone','cash','winter','file-b')))
  assert.throws(()=>compare(a,start('member','cash','summer','file-b')))
  assert.equal(compare(a,add(b,'skip',{field:'housing'})).proposals.length,0)
  assert.equal(planPage(a,{...live(a),member:'someone'},page(field('housing'))).edits.length,0)
})
test('wrong agency, unverified renewal and bundled paper fallback',()=>{
  const c=make('medicaid')
  assert.equal(nextStep(c,{...live(c),healthChannel:'state'}).step,'use-state-channel')
  assert.equal(nextStep(c,{...live(c),healthChannel:null}).step,'verify-health-screener')
  const renewal=make('recertify')
  assert.equal(nextStep(renewal,{...live(renewal),windowVerified:false}).step,'verify-action-window')
  assert.notEqual(service('bundle').alternative,service('snap').alternative)
})
test('all 32 program routes complete synthetic intake and respect the final handoff',()=>{
  for(const id of search().filter(k=>service(k).program)){
    let c=make(id)
    const visited=new Set()
    for(let first=intake(c);first.step==='ask-inline';first=intake(c)){
      assert.ok(!visited.has(first.field))
      visited.add(first.field)
      const f=blank.fields[first.field]
      assert.ok(!f.manual)
      const value=f.options?.includes('Yes')?true:first.field==='email'?'example@example.org':'Synthetic'
      c=answer(c,first.field,value)
    }
    assert.ok(visited.size>0,id)
    const channel=service(id).channel
    const l=live(c)
    assert.equal(nextStep(c,{...l,finalReview:true}).step,channel==='access-hra'?'applicant-review':'use-service-channel')
    c=add(c,'filing',{status:'attempted'})
    assert.equal(nextStep(c,l).step,'verify-receipt-before-retry')
    c=add(c,'filing',{status:'receipt'})
    assert.equal(nextStep(c,l).step,'track-proof-interviews-and-notices')
    for(const component of service(id).components)c=add(c,'decision',{component,status:'approved'})
    assert.deepEqual(project(c).undecided,[])
  }
})

import {reconcile} from './reconcile.mjs'
test('read-only tracker reconciliation never equates a portal label with an adjudication',()=>{
  const c=make('cash'),a={case:'alpha',person:'sample',period:'winter',program:'CA'}
  const s={...a,scope:scope(c),readApproved:true,matched:true,checkedOn:date}
  const d={asOf:past,notices:[{...a,person:'other',date,content:'hidden'}],
    requests:[{...a,proof:'item',required:true}],
    events:[{...a,proof:'item',date,source:'memo',status:'indexed'},
      {...a,period:'summer',date,proof:'item',source:'memo',status:'accepted'}]}
  const original=JSON.stringify(d)
  assert.throws(()=>reconcile(c,d,{...s,readApproved:false}))
  assert.equal(reconcile(c,d,s,{...live(c),accessible:false,status:'approved'}).portalStatus,'unknown')
  for(const status of ['pending','denied','approved','unknown']){
    const x=reconcile(c,d,s,{...live(c),accessible:true,status})
    assert.equal(x.portalStatus,status)
    assert.deepEqual(x.confirmedDecisions,{})
    assert.equal(x.verifyMissingNotices,true)
    assert.equal(x.requirements[0].status,'indexed')
    assert.equal(x.requirements[0].open,true)
    assert.equal(x.delivery,'check-notice-for-print-or-assisted-delivery')
    assert.ok(!/alpha|hidden|memo|sample/.test(JSON.stringify(x)))
  }
  assert.equal(JSON.stringify(d),original)
  d.events.push({...a,proof:'item',date,source:'notice',status:'accepted'})
  assert.equal(reconcile(c,d,s).requirements[0].status,'conflict')
})
