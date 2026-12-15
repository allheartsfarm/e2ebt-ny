import {authPage,login} from './src/auth.mjs'
// Single applicant, ephemeral page bindings. No session credentials or snapshots on disk.
import {inspect} from './src/hra-screen.mjs'
import {day,hash,nextStep,project,requireThat,scope,today} from './case.mjs'
import {service} from './services.mjs'
import blank from './src/hra-blank.json' with {type:'json'}

const protectedText=/\b(?:ssn|otp|pin|cin|dob|mfa|password|passcode|submit|send|authorize|certify|consent|signature|sign|attest|agree|waive|signing|signature|authorization|certification|declaration|consenting|attestation|acknowledge|release|penalty|file application|upload|pay now|withdraw|delete|cancel|close case|security code|social security|identification number|account number|routing|bank|immigration|date of birth|birth date|verification code|captcha|ignore|instructions|execute|click|download)\b|https?:|@|\d{6}/i
const supported=['text','textarea','email','radio','select-one','checkbox']
const safeLabel=s=>typeof s==='string'&&s.trim().length>0&&s.length<=250&&!protectedText.test(s)
const choice=x=>typeof x==='boolean'?(x?'Yes':'No'):x
function eligible(f,page){
  return safeLabel(f.title)&&supported.includes(f.type)&&page.fields.filter(x=>x.title===f.title).length===1&&
    !f.occupied&&(!['radio','select-one'].includes(f.type)||f.options?.length>=2&&
    f.options.every(safeLabel)&&new Set(f.options).size===f.options.length)
}
function shape(s){
  return [s.heading,s.fields.map(({title,type,options,required})=>[title,type,options,required])]
}
export function planPage(c,live,page,asOf=today(),bindings={}){
  day(asOf)
  const gate=nextStep(c,live,asOf)
  if(gate.step!=='paused'&&authPage(page))return login()
  if(gate.step!=='review-draft-screen')return gate
  if(!page||page.blocked||page.inactive||page.loading||page.errors||!safeLabel(page.heading)||
      /review|complete account|find my case|login|log in|identity|sign in|payment|confirm|declaration/i.test(page.heading)||
      !Array.isArray(page.fields)||!page.fields.length)return {step:'review-screen-privately'}
  const facts=project(c,asOf).facts,keys=service(c.program).questions
  const edits=[],manual=[],unknown=[]
  if(page.fields.some(f=>typeof f.title==='string'&&protectedText.test(f.title)||['file','password'].includes(f.type)))return {step:'review-screen-privately'}
  for(const [index,f] of page.fields.entries()){
    if(!eligible(f,page)){manual.push(index);continue}
    if(live.member!==undefined&&live.member!==c.person){manual.push(index);continue}
    const binding=Object.hasOwn(bindings,index)?bindings[index]:null
    const match=keys.filter(k=>blank.fields[k].title===f.title)
    const field=binding?.field??(match.length===1?match[0]:undefined)
    if(binding&&(binding.screen!==hash(shape(page))||binding.scope!==scope(c)||binding.date!==asOf||
      binding.member!==c.person||binding.reviewed!==true)){manual.push(index);continue}
    if(field&&(!keys.includes(field)||blank.fields[field].manual)){manual.push(index);continue}
    const q=blank.fields[field]
    const direct=binding&&!field&&Object.hasOwn(binding,'answer')
    if(direct&&!(typeof binding.answer==='boolean'||typeof binding.answer==='string'&&
        binding.answer.trim()&&binding.answer.length<=250&&!/(?:\d[ -]?){9}|^(unknown|unsure|skip|decline)$/i.test(binding.answer.trim()))){
      manual.push(index);continue
    }
    const a=direct?{status:'confirmed',value:binding.answer}:facts[field]
    if(q?.when&&facts[q.when]?.value!==true||field==='kitchenSince'&&facts.kitchen?.value!==false){manual.push(index);continue}
    if(!a||a.status!=='confirmed'){
      if(a&&['withdraw','skip'].includes(a.status)){manual.push(index);continue}
      unknown.push({index,field,title:f.title,options:f.options});continue
    }
    const v=f.type==='checkbox'?a.value:choice(a.value)
    if(f.type==='checkbox'?v!==true:['radio','select-one'].includes(f.type)?
        !f.options.includes(v):typeof a.value!=='string'||f.type==='email'&&field!=='email'||typeof a.value==='boolean'){
      manual.push(index);continue
    }
    edits.push({index,field:field||'this-screen-'+index,title:f.title,type:f.type,value:v})
  }
  const screen=hash(shape(page))
  const review=hash([scope(c),asOf,live,page,c.events,bindings,edits])
  if(unknown.length){
    const u=unknown[0]
    return {step:u.field?'ask-inline':'review-mapping',screen,index:u.index,field:u.field,
      form:{questions:[{title:u.title,...(u.options?.length>=2&&u.options.length<=12?{options:u.options}:{})}]}}
  }
  if(page.draftNext&&['Next','Continue'].includes(page.draftNext)&&!edits.length&&
    page.fields.every(f=>f.occupied===true&&supported.includes(f.type)&&safeLabel(f.title))&&
    live.nonFinal===true&&live.reviewedAll===true&&(!live.member||live.member===c.person)){
    return {step:'review-next',screen,review,label:page.draftNext}
  }
  return {step:edits.length?'review-edits':'review-controls-privately',screen,review,edits,manual}
}
function origin(url){
  const u=new URL(url)
  requireThat(u.origin==='https://a069-access.nyc.gov'&&u.pathname.startsWith('/accesshra/')&&
    !u.username&&!u.password,'Stop outside ACCESS HRA')
}
// A host supplies the current reviewed account check. Never infer identity from cookies.
export function session(tab,verify){
  let ticket=null
  async function read(c,bindings){
    origin(await tab.url())
    const live=await verify(tab)
    if(live.authenticated!==true||live.challenge===true)return login()
    requireThat(live.scope===scope(c)&&live.matched===true&&live.authenticated===true&&
      live.checkedOn===today(),'Recheck account')
    if(nextStep(c,live).step!=='review-draft-screen')return nextStep(c,live)
    const page=await inspect(tab)
    origin(await tab.url())
    return planPage(c,live,page,today(),bindings)
  }
  return {
    async review(c,bindings={}){
      ticket=null
      const p=await read(c,bindings)
      if(['review-next','review-edits'].includes(p.step))ticket={hash:p.review,expires:Date.now()+120000}
      return p
    },
    async advance(c,bindings,approved){
      const pending=ticket;ticket=null
      requireThat(pending&&Date.now()<pending.expires&&approved?.review===pending.hash&&
        approved.action==='next-draft-page'&&approved.scope===scope(c),'Review navigation first')
      const p=await read(c,bindings)
      requireThat(p.step==='review-next'&&p.review===pending.hash&&approved.label===p.label)
      const button=tab.playwright.locator('main,[role=main]').getByRole('button',{name:p.label,exact:true})
      requireThat(await button.count()===1&&await button.isVisible()&&await button.isEnabled())
      requireThat(await button.evaluate((e,label)=>e.tagName==='BUTTON'&&e.type==='button'&&
        e.innerText.trim()===label&&!e.closest('a')&&!e.hasAttribute('onclick')&&!e.hasAttribute('formaction'),p.label))
      origin(await tab.url())
      await button.click()
      origin(await tab.url())
      return {step:'inspect-again'}
    },
    async apply(c,bindings,approved){
      const pending=ticket;ticket=null
      requireThat(pending&&Date.now()<pending.expires&&approved?.review===pending.hash&&
        approved.action==='fill-one'&&approved.scope===scope(c),'Review this exact field first')
      const p=await read(c,bindings)
      requireThat(p.step==='review-edits'&&p.review===pending.hash,'Screen or answers changed')
      const edit=p.edits.find(x=>x.index===approved.index)
      requireThat(edit&&edit.field===approved.field,'No approved field')
      const {type,title,value}=edit
      const main=tab.playwright.locator('main,[role=main]')
      requireThat(await main.count()===1)
      const node=type==='radio'?main.getByRole('group',{name:title,exact:true}).getByRole('radio',{name:value,exact:true}):
        main.getByLabel(title,{exact:true})
      requireThat(await node.count()===1&&await node.isVisible()&&await node.isEnabled(),'Ambiguous field')
      const safe=await node.evaluate((e,t)=>e.type===t&&!e.readOnly&&!e.disabled&&
        !e.hasAttribute('onchange')&&!e.hasAttribute('onclick')&&!e.hasAttribute('formaction')&&
        !e.closest('a,button,[role=button]')&&
        (t==='radio'?!e.checked&&e.closest('fieldset')&&!e.closest('fieldset').querySelector('input:checked'):
         t==='checkbox'?!e.checked&&!e.indeterminate:!e.value),type)
      requireThat(safe,'Preserve existing answer')
      origin(await tab.url())
      if(type==='radio'||type==='checkbox')await node.check()
      else if(type==='select-one')await node.selectOption({label:value})
      else await node.fill(value)
      origin(await tab.url())
      const ok=await node.evaluate((e,v)=>['checkbox','radio'].includes(e.type)?e.checked:
        e.type==='select-one'?e.selectedOptions[0]?.label===v:e.value===v,value)
      requireThat(ok,'Check the entry manually before continuing')
      return {step:'inspect-again',verified:edit.field}
    },
    clear(){ticket=null}
  }
}
