import {login} from './auth.mjs'
import template from './hra-blank.json' with {type:'json'}
import {plan,inline} from './hra-flow.mjs'
import {pathToFileURL} from 'node:url'
import {readFileSync} from 'node:fs'
export function next(id,state={},date=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/New_York'}).format(new Date()),data=structuredClone(template)){
  const r=data.routes[id]
  if(!Object.hasOwn(data.routes,id))throw Error('Unknown route')
  const action=(step,more={})=>({id,step,path:r.path,guide:r.guide,source:r.source,...more})
  if(state.authenticated!==true && r.kind!=='referral')return action('secure-login',login())
  if(r.kind==='referral')return action('verify-referral')
  if(r.kind==='view')return action('inspect')
  if(r.kind==='private')return action('owner-action')
  if(!['none','draft','filed'].includes(state.existing))return action('check-applications')
  if(state.existing==='filed')return action('track-proof-and-notices')
  if((r.kind==='grant'||r.requiresActiveCA) && state.activeCA!==true)return action('verify-pending-or-standalone-route')
  if(state.available!==true)return action('check-actions-and-deadlines')
  if(state.existing==='draft'&&!state.resumed)return action('resume-matching-draft')
  if(!Array.isArray(state.visible))return action('read-current-screen')
  const ids=new Set(r.groups.flatMap(g=>data.groups[g]))
  if(state.visible.some(k=>!ids.has(k)))return action('map-new-field')
  if(state.privateEntry||state.visible.some(k=>data.fields[k].manual))return action('owner-action')
  const scope={...data,routes:{[id]:{...r,groups:['screen']}},groups:{screen:state.visible}}
  const batch=plan(scope,id,date,state.skipped||[])
  if(batch.remaining)return action('ask-inline',{form:inline(batch),ids:batch.questions.map(q=>q.id)})
  if(state.visible.some(k=>!Object.hasOwn(batch.defaults,k)))return action('resolve-or-save-draft')
  if(state.finalReview===true)return action('owner-review-sign-submit')
  if(!state.visible.length)return action('inspect-unmapped-screen')
  return action('confirm-suggestions',{suggestions:batch.defaults})
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  console.log(JSON.stringify(next(process.argv[2],process.argv[3]?JSON.parse(readFileSync(process.argv[3],'utf8')):{}),null,2))
}
