import {validateHandoff} from './src/handoff.mjs'
import {requireThat,project,scope,hash,today} from './case.mjs'

export function reviewedExport(c,approval){
  const current=project(c)
  requireThat(approval.reviewed===true&&approval.scope===scope(c)&&approval.revision===hash(c)&&
    approval.destination==='life-dashboard'&&approval.events.length>0&&!current.paused)
  const seen=new Set()
  const events=approval.events.map(({sourceId,id,evidenceType})=>{
    const e=c.events.find(x=>x.id===sourceId)
    requireThat(e&&e.date<=today()&&!seen.has(e.id)&&id!==sourceId)
    seen.add(e.id)
    const program=e.component||c.program
    const result={program,id,evidenceType,date:e.date,deadline:e.appealBy||e.due||null}
    if(e.kind==='decision'){
      requireThat(evidenceType==='official-notice'&&current.decisions[program]?.id===e.id&&
        current.decisions[program].status===e.status)
      return {...result,kind:'case',status:['denied','pending','closed'].includes(e.status)?e.status:'unknown'}
    }
    if(e.kind==='filing'){
      requireThat(['portal-observation','submission-receipt'].includes(evidenceType)&&current.filing===e.status)
      return {...result,kind:'application',status:['receipt','submitted'].includes(e.status)?'filed':'unknown'}
    }
    if(e.kind==='proof'){
      const item=current.requests.find(x=>x.id===e.id)
      requireThat(item&&!item.gaps.length)
      if(e.stage==='accepted')requireThat(['portal-observation','official-notice'].includes(evidenceType))
      const status={required:'required',collected:'collected',transmitted:'submitted',receipt:'receipt-saved',accepted:'accepted'}[e.stage]
      return {...result,kind:'document',status:status||'unknown'}
    }
    throw Error('Unexportable event')
  })
  return validateHandoff({schemaVersion:1,source:'e2ebt',reviewed:true,observedAt:approval.observedAt,events})
}
