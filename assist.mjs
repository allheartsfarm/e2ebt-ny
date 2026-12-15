import {session} from './draft.mjs'
import {scope,requireThat,project,nextStep,today,intake} from './case.mjs'
import {service} from './services.mjs'

// Re-inspect after every edit. A changed branch, account, question or value ends a batch.
export async function assist(tab,c,{verify,review,bindings={},limit=25}){
  requireThat(Number.isInteger(limit)&&limit>0&&limit<=60)
  const browser=session(tab,verify),done=[]
  try{
    const first=await browser.review(c,bindings)
    if(!['review-edits','review-next'].includes(first.step))return first
    const permission=await review(structuredClone(first))
    if(permission?.scope!==scope(c)||permission.review!==first.review)return {step:'paused'}
    if(first.step==='review-next')return browser.advance(c,bindings,permission)
    if(permission.action!=='fill-selected'||!Array.isArray(permission.indexes))return {step:'paused'}
    const accepted=first.edits.filter(e=>permission.indexes.includes(e.index))
    requireThat(accepted.length>0&&accepted.length===permission.indexes.length)
    const before=JSON.stringify(c),expires=Date.now()+120000
    for(const edit of accepted.slice(0,limit)){
      const p=await browser.review(c,bindings)
      if(p.step!=='review-edits'||p.screen!==first.screen||Date.now()>=expires||
         JSON.stringify(c)!==before||!p.edits.some(e=>JSON.stringify(e)===JSON.stringify(edit)))
        return {step:'review-changed-screen',done}
      const result=await browser.apply(c,bindings,{action:'fill-one',review:p.review,scope:scope(c),field:edit.field,index:edit.index})
      done.push(result.verified)
    }
    return {step:'inspect-again',done}
  }finally{browser.clear()}
}

export function agenda(c,live={},date=today()){
  const r=service(c.program),p=project(c,date),gate=nextStep(c,live,date)
  const actions=[]
  for(const d of p.deadlines)actions.push({task:'review-deadline',...d})
  for(const q of p.open)actions.push({task:['receipt','indexed','transmitted'].includes(q.stage)?
    'confirm-indexing-or-acceptance':q.stage==='unavailable'||q.stage==='declined'?
    'review-alternatives':'resolve-proof',proof:q.proof,member:q.member,gaps:q.gaps})
  for(const t of p.pending)actions.push({task:t.task,status:t.status})
  if(gate.step==='applicant-review')actions.push({task:'review-full-form-and-save-filing-receipt'})
  if(gate.step==='track-proof-interviews-and-notices'){
    if(['one-shot','bundle','cash','snap','recertify','ca-renew'].includes(r.id))
      actions.push({task:'check-interview-instructions-and-access-needs'})
    actions.push({task:'check-required-documents-uploads-case-record-and-paper-mail'})
  }
  if(gate.step==='review-decisions-and-deadlines'){
    for(const e of Object.values(p.decisions)){
      const task={denied:'review-reasons-and-appeal-instructions',partial:'review-reasons-and-appeal-instructions',
        pending:'check-status',approved:'verify-access-and-renewal',withdrawn:'confirm-withdrawal',
        conflict:'resolve-conflict',closed:'verify-closure-and-appeal-instructions'}[e.status]
      actions.push({task,component:e.component})
    }
    for(const component of p.undecided)actions.push({task:'check-separate-decision',component})
  }
  return {gate,actions,question:gate.step==='review-draft-screen'?intake(c,date):null}
}
