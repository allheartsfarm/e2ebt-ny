import {login,authPage,onPortal} from './auth.mjs'
// Read only visible labels, never DOM values. Supply a browser tab from the active chat.
import {next} from './hra-next.mjs'
import template from './hra-blank.json' with {type:'json'}
const sensitive=/social security|\bssn\b|\bcin\b|id number|number \(cin\)|date of birth|birth date|password|pin code|signatur|certif|attest|consent|authoriz|agree to|bank account|routing number|immigration number|verification code|captcha|\bsubmit\b|\bDOB\b/i
const safeOrigin=onPortal
export async function inspect(tab){
  if(!safeOrigin(await tab.url()))throw Error('Check official origin')
  const page=await tab.playwright.evaluate(()=>{
    const clean=x=>(x||'').replace(/\s+/g,' ').trim()
    const visible=e=>e.getClientRects().length>0&&getComputedStyle(e).visibility!=='hidden'
    if([...document.querySelectorAll('input[type=password],input[autocomplete~="username"],input[autocomplete~="one-time-code"],input[autocomplete~="current-password"],input[autocomplete~="new-password"]')].some(visible))return {authenticationRequired:true}
    const root=document.querySelector('main,[role=main]')
    if(!root)return {blocked:'No main region'}
    const heading=clean(root.querySelector('h1,h2')?.innerText)
    const fields=[],radios=new Map()
    for(const e of root.querySelectorAll('input,textarea,select,[role=radio],[role=checkbox],[role=combobox], [contenteditable=true]')){
      if(!visible(e)||e.disabled||e.readOnly||['button','reset','submit','hidden','image'].includes(e.type))continue
      const label=clean(e.getAttribute('aria-label')||e.labels?.[0]?.innerText||e.getAttribute('aria-labelledby')?.split(/\s+/).map(k=>document.getElementById(k)?.innerText).join(' '))
      if(/password|passcode|otp|mfa|one.time|verification.code|security.question|username|pin.code/i.test([e.name,e.id,e.placeholder].join(' ')))return {authenticationRequired:true}
      const group=e.closest('fieldset,[role=radiogroup],[role=group]')
      const question=clean(group?.querySelector('legend')?.innerText||group?.getAttribute('aria-label'))
      const type=e.getAttribute('role')||e.type||'other'
      if(type==='radio'){
        const key=group||e.name||e
        if(!radios.has(key)){const item={title:question,type,options:[],occupied:false};fields.push(item);radios.set(key,item)}
        radios.get(key).options.push(label);if(e.checked||e.getAttribute('aria-checked')==='true')radios.get(key).occupied=true
      }else fields.push({title:label,type,occupied:!!(type==='checkbox'?e.checked:e.value),required:e.required||e.getAttribute('aria-required')==='true',options:e.options?[...e.options].filter(o=>!o.disabled).map(o=>clean(o.label)).filter(Boolean):[]})
    }
    const buttons=[...root.querySelectorAll('button,input[type=button],input[type=submit],[role=button]')].filter(visible)
    const actions=buttons.map(b=>clean(b.innerText||b.getAttribute('aria-label')||b.value))
    const forward=buttons.filter((b,i)=>['Next','Continue'].includes(actions[i])&&b.tagName==='BUTTON'&&b.type==='button'&&!b.disabled&&!b.hasAttribute('formaction'))
    const draftNext=forward.length===1&&!actions.some(a=>/submit|attest|pay now|certify|sign and|send|agree|file now/i.test(a))?clean(forward[0].innerText):null
    return {heading,fields,draftNext,inactive:/case is not currently active/i.test(root.innerText),loading:!heading||!!root.querySelector('[aria-busy=true]'),errors:root.querySelectorAll('[aria-invalid=true]').length}
  })
  if(!safeOrigin(await tab.url()))throw Error('Origin changed')
  return authPage(page)?{authenticationRequired:true}:page
}
export function screen(id,s,state,date,data=structuredClone(template)){
  if(authPage(s))return login()
  const warnings=[]
  if(id==='storage')warnings.push('Check whether a pending emergency request exists and covers storage, location and vendor eligibility, size, payoff and payment cutoff. An auction date is not a payment deadline.')
  if(id==='restaurant')warnings.push('Lack of reliable cooking access merits review. Check the actual cooking arrangement and available CA actions.')
  if(id==='medicaid')warnings.push('Confirm current coverage separately. A benefit card does not prove active enrollment.')
  if(s.inactive)return {step:'verify-pending-or-standalone-route',warnings}
  if(s.blocked||s.loading||!s.heading)return {step:'inspect-again',warnings}
  if(s.errors)return {step:'review-errors',warnings}
  if(/complete account setup|find my case|identity verification|sign and submit|log in/i.test(s.heading))return {step:'owner-action',warnings}
  const route=data.routes[id]
  if(!route)throw Error('Unknown route')
  const controls=s.fields||[]
  const known=[],unknown=[],manual=[],used=new Set()
  const scope=new Set(route.groups.flatMap(g=>data.groups[g]))
  for(const [index,f] of controls.entries()){
    const title=f.title?.trim(), options=(f.options||[]).filter(Boolean)
    if(!title||used.has(title)||title.length>400||/^(radio button|select|yes|no)$/i.test(title)||sensitive.test(title)||/password|file|hidden/.test(f.type)||options.some(x=>sensitive.test(x)||/\d{6}/.test(x))||/\d{6}|@/.test(title)){manual.push(index);continue}
    used.add(title)
    const ids=[...scope].filter(k=>data.fields[k].title===title)
    if(ids.length===1){
      const key=ids[0],v=data.answers[key]?.value
      const choice=typeof v==='boolean'?(v?'Yes':'No'):v
      if(data.fields[key].manual){manual.push(index);continue}
      if(!options.length||v===undefined||options.includes(choice)){known.push(key);continue}
    }
    if(['radio','combobox','select-one'].includes(f.type)&&!options.length){manual.push(index);continue}
    const multi=['checkbox','select-multiple'].includes(f.type)
    unknown.push({index,title:multi?title+' (List every applicable choice, or say unsure.) '+options.join(' / '):title,...(!multi&&options.length>1&&options.length<=12?{options}:{})})
  }
  const result=next(id,{...state,visible:known},date,data)
  if(!['inspect-unmapped-screen','ask-inline','confirm-suggestions','resolve-or-save-draft'].includes(result.step))return {...result,warnings}
  if(manual.length)return {step:'review-controls-privately',manual,warnings}
  if(unknown.length){
    const batch=unknown.slice(0,1)
    return {step:'ask-inline',form:{questions:batch.map(({index,...q})=>q)},indexes:batch.map(q=>q.index),warnings}
  }
  return {...result,warnings}
}

// Only approved exact text prompts. Never click Next, set signatures or overwrite existing values.
export async function fillConfirmed(tab,id,state,date,confirmedKeys,data=structuredClone(template)){
  const report=[]
  for(const key of confirmedKeys){
    if(!safeOrigin(await tab.url()))throw Error('Origin changed')
    const before=await inspect(tab), decision=screen(id,before,state,date,data)
    if(before.errors||decision.step!=='confirm-suggestions'||!Object.hasOwn(decision.suggestions,key))throw Error('Field needs review')
    const field=data.fields[key],v=decision.suggestions[key]
    const control=before.fields.find(f=>f.title===field.title)
    if(!control||sensitive.test(field.title)||field.manual||typeof v!=='string'||!['text','textarea','email'].includes(control.type))throw Error('Review control manually')
    const locator=tab.playwright.getByLabel(field.title,{exact:true})
    if(await locator.count()!==1||!await locator.isVisible()||!await locator.isEnabled())throw Error('Ambiguous field')
    const ok=await locator.evaluate(e=>!!e.closest('main,[role=main]')&&!e.value&&!e.readOnly&&['text','email','textarea'].includes(e.type)&&!e.getAttribute('onchange'))
    if(!ok||!safeOrigin(await tab.url()))throw Error('Preserve existing entry or review behavior')
    await locator.fill(v)
    if(!await locator.evaluate((e,x)=>e.value===x,v))throw Error('Check entry before continuing')
    report.push(key)
  }
  return report
}
