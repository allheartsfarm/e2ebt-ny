// Instructions for the ChatGPT host. Never accept credential values here.
export const portal='https://a069-access.nyc.gov/accesshra/'
export function onPortal(url){
  try{
    const u=new URL(url)
    return u.origin===new URL(portal).origin&&!u.username&&!u.password&&u.pathname.startsWith('/accesshra/')
  }catch{return false}
}
export function login(){
  return {step:'secure-login',actor:'ChatGPT',url:portal,
    instruction:'Open ACCESS HRA in the supported browser. Use its secure sign-in prompt or hand control to the applicant. Never ask for login details in chat.',
    resume:'Check the signed-in account and intended applicant again before reading case information.'}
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
export async function ensureLogin(host){
  if(typeof host?.openPortal!=='function'||typeof host?.observeSession!=='function')
    return {...login(),step:'browser-unavailable'}
  const tab=await host.openPortal(portal)
  if(!tab||!onPortal(await tab.url()))return {step:'stop-check-origin'}
  const state=await host.observeSession(tab)
  if(!onPortal(await tab.url()))return {step:'stop-check-origin'}
  if(state?.authenticated===true&&state?.challenge!==true){
    if(state.matched!==true)return {step:'verify-account'}
    return {step:'check-applications'}
  }
  if(state?.authenticated!==false&&state?.challenge!==true)return {step:'inspect-again'}
  if(state.handoffPending===true)return {step:'await-applicant'}
  const handoff=host.secureSignIn??host.requestTakeover
  if(typeof handoff!=='function')return {...login(),step:'browser-unavailable'}
  await handoff.call(host,tab)
  return {step:'await-applicant'}
}
