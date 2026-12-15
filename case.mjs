import {login} from './src/auth.mjs'
import {createHash} from 'node:crypto'
import blank from './src/hra-blank.json' with {type:'json'}
import {service} from './services.mjs'

export const today=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'America/New_York'}).format(new Date())
export const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex')
export function requireThat(ok,message='Review the case input'){if(!ok)throw Error(message)}
export function day(x){
  requireThat(typeof x==='string'&&/^20\d\d-\d\d-\d\d$/.test(x)&&Number.isFinite(Date.parse(x))&&
    new Date(x).toISOString().startsWith(x),'Use an exact date')
  return x
}
export function key(x){
  requireThat(typeof x==='string'&&/^[a-z][a-z0-9_-]{0,47}$/i.test(x)&&
    !Object.hasOwn(Object.prototype,x)&&!/\d{6}/.test(x),'Use an opaque alias')
  return x
}
const text=x=>typeof x==='string'&&x.trim()&&x.length<=400&&!/[\u0000-\u001f]|\b(?:password|ssn|otp|pin code|routing number|passcode)\b|(?:\d[ -]?){9}/i.test(x)
const oneOf=(x,options)=>requireThat(options.includes(x))
export function start(person,program,period,caseKey){
  service(program)
  return {version:1,person:key(person),program,period:key(period),caseKey:key(caseKey),events:[]}
}
export const scope=c=>hash([c.version,c.person,c.program,c.period,c.caseKey])
const stages=['required','collected','reviewed','transmitted','receipt','indexed','accepted','waived','rejected','missing','conflict','unavailable','declined']
const common=['scope','id','kind','date','ref']
const allowed={
  answer:['field','value','replace'],skip:['field'],withdraw:['field'],
  proof:['proof','member','stage','due','pages','expected','expires','signed','signatureRequired'],
  notice:['category','due'],filing:['status'],decision:['component','status','appealBy','supersedes'],
  task:['task','due','status'],referral:['status'],pause:[],resume:[]
}
function validate(c,e){
  requireThat(e.scope===scope(c),'Wrong case scope')
  key(e.id);key(e.ref);day(e.date)
  requireThat(Object.hasOwn(allowed,e.kind)&&Object.keys(e).every(k=>common.includes(k)||allowed[e.kind].includes(k)))
  const r=service(c.program)
  if(['answer','skip','withdraw'].includes(e.kind)){
    requireThat(r.questions.includes(e.field)&&!blank.fields[e.field].manual,'Private or unrelated field')
    if(e.kind==='answer'){
      const f=blank.fields[e.field]
      if(f.options?.includes('Yes')&&f.options.includes('No'))requireThat(typeof e.value==='boolean','Confirm yes or no')
      else requireThat(text(e.value)&&!/^(skip|unknown|unsure|decline)$/i.test(e.value.trim())&&
        (!f.options||f.options.includes(e.value)),'Review text privately')
      if(e.field==='email')requireThat(/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(e.value))
      if(e.field==='mailing')requireThat(!e.value.includes('@'),'Email and postal contact are separate')
      if(e.replace!==undefined)requireThat(typeof e.replace==='boolean')
    }
  }
  for(const f of ['due','expires','appealBy'])if(e[f]!=null)day(e[f])
  if(e.kind==='proof'){
    key(e.proof);key(e.member);oneOf(e.stage,stages)
    for(const f of ['pages','expected'])if(e[f]!==undefined)requireThat(Number.isSafeInteger(e[f])&&e[f]>=0)
    for(const f of ['signed','signatureRequired'])if(e[f]!==undefined)requireThat(typeof e[f]==='boolean')
  }
  if(e.kind==='notice')key(e.category)

  if(e.kind==='task'){key(e.task);oneOf(e.status,['open','scheduled','done','cancelled'])}
  if(e.kind==='filing'){
    requireThat(r.program)
    oneOf(e.status,['attempted','submitted','receipt','pending','not-received'])
  }
  if(e.kind==='referral'){requireThat(r.kind==='referral');oneOf(e.status,['requested','received','scheduled','completed','unavailable'])}
  if(e.kind==='decision'){
    requireThat(r.program&&r.components.includes(e.component))
    oneOf(e.status,['approved','denied','partial','pending','withdrawn','closed'])
    if(e.supersedes)key(e.supersedes)
  }
}
export function append(c,e){
  validate(c,e)
  const prior=c.events.find(v=>v.id===e.id)
  if(prior){requireThat(hash(prior)===hash(e),'Conflicting event ID');return c}
  requireThat(!c.events.some(x=>x.kind==='withdraw'&&x.field===e.field&&e.date<x.date),'Cannot restore redacted answers')
  if(e.kind==='withdraw')requireThat(!c.events.some(old=>old.field===e.field&&old.date>e.date),'Check withdrawal date')
  // Withdrawal removes prior values from the new working copy.
  const events=c.events.map(v=>e.kind==='withdraw'&&v.kind==='answer'&&e.field===v.field?
    {id:v.id,scope:v.scope,date:v.date,kind:'withdraw',field:v.field,ref:'redacted'}:v)
  return {...c,events:[...events,structuredClone(e)]}
}
export function project(c,asOf=today()){
  const r=service(c.program),facts={},proofs={},decisions={},tasks={},notices=[],seen=new Set()
  day(asOf)
  let filing=null,referral=null,paused=false
  for(const e of [...c.events].sort((a,b)=>a.date.localeCompare(b.date))){
    validate(c,e);requireThat(!seen.has(e.id));seen.add(e.id)
    if(e.date>asOf)continue
    if(e.kind==='answer'){
      const old=facts[e.field]
      const conflict=old&&!e.replace&&(old.status==='conflict'||(old.status==='confirmed'&&old.value!==e.value))
      facts[e.field]=conflict?{status:'conflict'}:{status:'confirmed',value:e.value,date:e.date,ref:e.ref}
    }
    if(['skip','withdraw'].includes(e.kind))facts[e.field]={status:e.kind}
    if(e.kind==='proof'){
      const k=e.member+':'+e.proof
      const prior=proofs[k]||{}
      if(['collected','missing','rejected'].includes(e.stage)){
        delete prior.pages
        delete prior.signed
        delete prior.expires
      }
      proofs[k]={...prior,...e}
    }
    if(e.kind==='task')tasks[e.task]=e
    if(e.kind==='notice')notices.push(e)
    if(e.kind==='decision'){
      const old=decisions[e.component]
      decisions[e.component]=old&&old.status!=='pending'&&old.status!==e.status&&e.supersedes!==old.id?
        {...e,status:'conflict'}:e
    }
    if(e.kind==='filing'){
      if(e.status==='not-received'&&['receipt','pending'].includes(filing))filing='conflict'
      else if(filing!=='conflict')filing=e.status
    }
    if(e.kind==='referral')referral=e.status
    if(e.kind==='pause'||e.kind==='resume')paused=e.kind==='pause'
  }
  for(const [id,a] of Object.entries(facts)){
    if(a.status==='confirmed'&&blank.fields[id].current&&a.date!==asOf)facts[id]={status:'reconfirm'}
  }
  const requests=Object.values(proofs).map(p=>{
    const gaps=[]
    if(p.expected!=null&&p.expected!==p.pages)gaps.push('page count')
    if(p.expires&&p.expires<asOf)gaps.push('expired')
    if(p.signatureRequired&&p.signed!==true)gaps.push('signature')
    return {...p,gaps,open:p.stage!=='waived'&&(p.stage!=='accepted'||!!gaps.length)}
  })
  const open=requests.filter(x=>x.open)
  const pending=Object.values(tasks).filter(t=>!['done','cancelled'].includes(t.status))
  const deadlines=[...open,...pending,...notices,...Object.values(decisions)].flatMap(e=>{
    const due=e.appealBy||e.due
    return due?[{id:e.id,due,kind:e.kind,days:(Date.parse(due)-Date.parse(asOf))/86400000}]:[]
  }).sort((a,b)=>a.days-b.days)
  return {asOf,program:r.id,scope:scope(c),facts,requests,open,pending,notices,decisions,filing,referral,paused,deadlines,
    undecided:r.components.filter(k=>!decisions[k]||['conflict','pending'].includes(decisions[k].status))}
}
export function intake(c,asOf=today()){
  const r=service(c.program),p=project(c,asOf)
  if(p.paused)return {step:'paused'}
  const missing=[],manual=[],deferred=[]
  for(const field of r.questions){
    const f=blank.fields[field],a=p.facts[field]
    if(f.manual){manual.push(field);continue}
    if(f.when&&p.facts[f.when]?.value!==true)continue
    if(field==='kitchenSince'&&p.facts.kitchen?.value!==false)continue
    if(a?.status==='confirmed')continue
    if(['skip','withdraw'].includes(a?.status)){deferred.push(field);continue}
    missing.push(field)
  }
  if(!missing.length)return {step:'verify-current-screen',manual,deferred}
  const field=missing[0],{title,options}=blank.fields[field]
  return {step:'ask-inline',field,remaining:missing.length,reason:p.facts[field]?.status||'missing',
    form:{questions:[{title,...(options?{options:[...new Set([...options,'Skip'])]}:{})}]}}
}
export function nextStep(c,live={},asOf=today()){
  const r=service(c.program),p=project(c,asOf)
  const step=(step,extra={})=>({step,source:r.source,path:r.path,deadlines:p.deadlines,...extra})
  if(p.paused)return step('paused')
  if(r.kind==='referral')return step(p.referral?'track-referral':'verify-referral',{status:p.referral,guide:r.guide})
  if(['login','mfa'].includes(r.id))return login()
  if(r.kind==='private')return step('applicant-action')
  if(Object.keys(p.decisions).length)return step('review-decisions-and-deadlines',{decisions:p.decisions,undecided:p.undecided,open:p.open})
  if(p.filing&&p.filing!=='not-received'||['filed','pending'].includes(live.existing)){
    return step(['receipt','pending'].includes(p.filing)?'track-proof-interviews-and-notices':'verify-receipt-before-retry',
      {open:p.open,pending:p.pending,alternative:r.alternative})
  }
  if(live.accessible===false||r.channel==='child-support-app')return step('use-service-channel',{channel:r.channel,guide:r.guide,alternative:r.channel==='child-support-app'?r.source:r.alternative})
  if(live.authenticated!==true||live.challenge===true)return step('secure-login',login())
  if(live.matched!==true||live.checkedOn!==asOf||live.scope!==p.scope)return step('verify-account')
  if(r.kind==='view')return step('inspect',{guide:r.guide})
  if(!['none','draft'].includes(live.existing))return step('check-applications')
  if(r.related.length&&(live.overlapChecked!==true||live.overlap!==false)||live.overlap===true)return step('check-overlapping-filings',{related:r.related})
  if(r.activeCA&&live.activeCA!==true)return step('verify-active-case-or-separate-request',{alternative:r.alternative})
  if(r.section==='Health'&&['medicaid','msp'].includes(c.program)){
    if(live.healthChannel==='state')return step('use-state-channel',{source:'https://nystateofhealth.ny.gov/'})
    if(live.healthChannel!=='hra')return step('verify-health-screener')
  }
  if(['change','renew'].includes(r.kind)&&live.windowVerified!==true)return step('verify-action-window')
  if(live.available!==true)return step('verify-action-window',{alternative:r.alternative})
  if(live.existing==='draft'&&live.resumed!==true)return step('resume-matching-draft')
  if(live.errors||live.loading||live.blocked)return step('inspect-again')
  if(live.finalReview===true)return step('applicant-review',{open:p.open,pending:p.pending,notice:'Verify entries, disclosures and deadlines. Applicant signs and files. Record the outcome before any retry.'})
  return step('review-draft-screen',{candidateProof:r.candidateProof})
}
