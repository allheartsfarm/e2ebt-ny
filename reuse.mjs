import {hash,project,scope,requireThat,append,today} from './case.mjs'
import {service} from './services.mjs'

// Reuse ordinary contact and housing facts only after reviewing the same person and dates.
// A change of applicant, date, answer, destination or associated case voids approval.
const transferable=['preferred','email','language','housing','mailing']
export function compare(from,to,date=today()){
  requireThat(from.person===to.person&&from.period===to.period&&scope(from)!==scope(to))
  const a=project(from,date),b=project(to,date)
  requireThat(!a.paused&&!b.paused)
  const fields=transferable.filter(k=>service(to.program).questions.includes(k)&&
    a.facts[k]?.status==='confirmed'&&a.facts[k].date===date&&!b.facts[k])
  return {review:hash([from,to,date,fields]),source:scope(from),target:scope(to),
    proposals:fields.map(field=>({field,value:a.facts[field].value}))}
}
export function reuse(from,to,selection,date=today()){
  const p=compare(from,to,date)
  requireThat(selection.action==='confirm-transfer'&&selection.review===p.review&&
    selection.target===p.target&&selection.source===p.source&&Array.isArray(selection.fields)&&
    selection.fields.length>0&&new Set(selection.fields).size===selection.fields.length)
  let updated=to
  for(const field of selection.fields){
    const item=p.proposals.find(r=>r.field===field)
    requireThat(item,'Not an approved proposal')
    updated=append(updated,{scope:p.target,id:'confirmed-'+field+'-'+updated.events.length,
      ref:'applicant-confirmation',date,kind:'answer',...item})
  }
  return updated
}
