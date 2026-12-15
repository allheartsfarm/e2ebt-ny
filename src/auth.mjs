// Instructions for the ChatGPT host. Never accept credential values here.
// Every portal in portals.json (ACCESS HRA, MyChart, my Social Security) uses the same
// secure sign-in: the applicant types on the portal's or identity provider's own page.
import portals from '../portals.json' with {type:'json'}
export {portals}
export const portal=portals.accesshra.home
function find(id){
  if(!Object.hasOwn(portals,id))throw Error(`Unknown portal ${id}. Try: ${Object.keys(portals).join(', ')}`)
  return portals[id]
}
function parse(url){
  try{const u=new URL(url);return u.username||u.password||u.protocol!=='https:'?null:u}catch{return null}
}
// On the portal itself (where case information can be read).
export function onPortal(url,id='accesshra'){
  const p=find(id),u=parse(url)
  return !!u&&p.origins.includes(u.origin)&&(!p.pathPrefix||u.pathname.startsWith(p.pathPrefix))
}
// On the portal or on the identity provider it sends people to for sign-in (Login.gov, ID.me).
export function onSignIn(url,id='accesshra'){
  const u=parse(url)
  return onPortal(url,id)||(!!u&&(find(id).identity||[]).includes(u.origin))
}
export function login(id='accesshra'){
  const p=find(id)
  if(id==='accesshra')return {step:'secure-login',actor:'ChatGPT',url:portal,
    instruction:'Open ACCESS HRA in the supported browser. Use its secure sign-in prompt or hand control to the applicant. Never ask for login details in chat.',
    resume:'Check the signed-in account and intended applicant again before reading case information.'}
  return {step:'secure-login',actor:'ChatGPT',portal:id,url:p.home,
    instruction:`Open ${p.name} in the supported browser. Use its secure sign-in prompt or hand control to the applicant${(p.identity||[]).length?', including on the identity provider page':''}. Never ask for login details, codes, ID photos or SSNs in chat.`+(p.signInNote?' '+p.signInNote:''),
    resume:'Check the signed-in account and intended applicant again before reading any information.'}
}
const auth=/\b(?:sign ?in|log ?in|log ?on|user ?(?:name|id)|pass ?(?:word|code|phrase|key)|pin|otp|mfa|2fa|captcha|authenticat(?:e|ion|or)|one time|security (?:question|answer|key|code)|(?:verification|recovery|access|backup|confirmation|activation|login|six digit|digit|text|email) code|(?:enter|type|send|resend|sent|receive|verify|check).{0,32}\bcode|code (?:we|sent|from|to)|two (?:factor|step)|reset your account|verify your (?:identity|account|email|phone))\b/i
export function isAuth(x){
  if(typeof x!=='string')return false
  const label=x.normalize('NFKC').replace(/[-_‐‑–—\s]+/gu,' ').trim()
  return /^code[:?]?$/i.test(label)||auth.test(label.replace(/\b(?:zip|postal|area) code\b/ig,'postal field'))
}
export function credentialField(f){
  return f?.type==='password'||[f?.title,f?.autocomplete,f?.placeholder,f?.name,...(f?.options||[])].some(isAuth)
}
export function authPage(s){
  return s?.authenticationRequired===true||isAuth(s?.heading)||(s?.fields||[]).some(credentialField)
}
// Host callbacks must use the supported browser's own authentication UI.
// A handoff ends this call. Run again after control returns, never trust a prior login flag.
export async function ensureLogin(host,id='accesshra'){
  const p=find(id)
  if(typeof host?.openPortal!=='function'||typeof host?.observeSession!=='function')
    return {...login(id),step:'browser-unavailable'}
  const tab=await host.openPortal(p.home)
  if(!tab||!onSignIn(await tab.url(),id))return {step:'stop-check-origin'}
  const state=await host.observeSession(tab)
  const url=await tab.url()
  if(!onSignIn(url,id))return {step:'stop-check-origin'}
  if(state?.authenticated===true&&state?.challenge!==true&&onPortal(url,id)){
    if(state.matched!==true)return {step:'verify-account'}
    return {step:id==='accesshra'?'check-applications':'signed-in'}
  }
  if(state?.authenticated!==false&&state?.challenge!==true&&onPortal(url,id))return {step:'inspect-again'}
  if(state?.handoffPending===true)return {step:'await-applicant'}
  const handoff=host.secureSignIn??host.requestTakeover
  if(typeof handoff!=='function')return {...login(id),step:'browser-unavailable'}
  await handoff.call(host,tab)
  return {step:'await-applicant'}
}
