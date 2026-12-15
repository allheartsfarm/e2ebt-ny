// On-demand, read-only projection. The caller supplies reviewed local scope.
// No personal values, identifiers, notice titles or contents in output.
import {requireThat,day,scope,project,today} from './case.mjs'
import {service} from './services.mjs'

const proofStates=['accepted','rejected','indexed','uploaded','transmitted','waived','missing','worker-only']
export function reconcile(c,tracker,selection,live={},asOf=today()){
  const p=project(c,asOf)
  requireThat(selection.scope===scope(c)&&selection.readApproved===true&&!p.paused)
  requireThat(selection.matched===true&&selection.checkedOn===asOf)
  const keys=['case','person','program','period']
  requireThat(keys.every(k=>typeof selection[k]==='string'&&selection[k].trim()))
  const matches=x=>keys.every(k=>selection[k]===x[k])
  const choose=k=>{
    requireThat(Array.isArray(tracker[k]))
    return tracker[k].map((v,index)=>({v,index})).filter(x=>matches(x.v))
  }
  const notices=choose('notices').filter(({v})=>day(v.date)<=asOf)
  const proofs=choose('events').filter(({v})=>day(v.date)<=asOf&&v.source&&proofStates.includes(v.status))
  const requirements=choose('requests').map(({v,index})=>{
    const evidence=proofs.filter(x=>x.v.proof&&x.v.proof===v.proof)
      .sort((a,b)=>b.v.date.localeCompare(a.v.date)||(b.v.sequence||0)-(a.v.sequence||0))
    const last=evidence[0]?.v
    const ambiguous=last&&evidence.some(({v:x})=>x.date===last.date&&
      (x.sequence||0)===(last.sequence||0)&&x.status!==last.status)
    let status=last?.status||'unverified'
    if(ambiguous||v.required===true&&['accepted','waived'].includes(status))status='conflict'
    const due=v.due?day(v.due):null
    return {requestIndex:index,due,status,open:!['accepted','waived'].includes(status),
      evidenceIndexes:evidence.map(x=>x.index)}
  })
  const verified=live.accessible===true&&live.checkedOn===asOf&&live.scope===scope(c)&&
    live.authenticated===true&&live.matched===true
  const status=verified&&['pending','active','denied','closed','approved'].includes(live.status)?live.status:'unknown'
  const upload=verified&&live.uploadAvailable===true
  const needsNotice=['denied','closed','approved'].includes(status)&&
    !notices.some(x=>x.index===selection.reviewedDecisionNotice&&selection.confirmedDecision===status)
  return {asOf,trackerAsOf:day(tracker.asOf),needsRefresh:tracker.asOf!==asOf,portalStatus:status,
    filing:p.filing,confirmedDecisions:Object.fromEntries(Object.entries(p.decisions).map(([k,v])=>[k,v.status])),
    notices:notices.map(({index,v})=>({index,date:v.date,unreadAtReview:v.priorUnread===true})),
    verifyMissingNotices:!verified||!notices.length||needsNotice,requirements,
    next:needsNotice?'obtain-and-review-current-notice':!verified?'review-offline-or-sign-in':
      requirements.some(q=>q.open)?'verify-outstanding-proof':'verify-case-and-next-deadline',
    delivery:upload?'review-person-program-proof-and-approval':'check-notice-for-print-or-assisted-delivery',
    alternative:service(c.program).alternative}
}
