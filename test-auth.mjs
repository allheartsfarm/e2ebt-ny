import test from 'node:test'
import assert from 'node:assert/strict'
import {ensureLogin,portal,login} from './src/auth.mjs'
import {screen,inspect} from './src/hra-screen.mjs'
import {learn} from './src/hra-flow.mjs'
import {next} from './src/hra-next.mjs'
import {applicant} from './src/hra-applicant.mjs'
import template from './src/hra-blank.json' with {type:'json'}
import {start,scope,today,nextStep} from './case.mjs'
import {planPage} from './draft.mjs'
const c=start('example','snap','current','alpha')
const live={scope:scope(c),authenticated:true,checkedOn:today(),matched:true,existing:'none',available:true,overlapChecked:true,overlap:false}
test('secure prompts go to the browser and stop for the applicant',async()=>{
  let state={authenticated:false},hands=0
  const tab={url:async()=>portal}
  const host={openPortal:async url=>{assert.equal(url,portal);return tab},observeSession:async()=>state,
    requestTakeover:async t=>{assert.equal(t,tab);hands++}}
  assert.equal((await ensureLogin(host)).step,'await-applicant')
  state.handoffPending=true
  assert.equal((await ensureLogin(host)).step,'await-applicant')
  state={authenticated:true,matched:false}
  assert.equal((await ensureLogin(host)).step,'verify-account')
  state.matched=true
  assert.equal((await ensureLogin(host)).step,'check-applications')
  assert.equal(hands,1)
  state.challenge=true
  assert.equal((await ensureLogin({...host,secureSignIn:async()=>{hands+=2}})).step,'await-applicant')
  assert.equal(hands,3)
  assert.equal((await ensureLogin({...host,requestTakeover:null})).step,'browser-unavailable')
  assert.equal((await ensureLogin({...host,openPortal:async()=>({url:async()=>'https://example.org/accesshra/'})})).step,'stop-check-origin')
  assert.equal(hands,3)
})
test('sign-in fields cannot become chat questions, learned fields or proposed edits',async()=>{
  for(const title of ['Code','One-time code','Enter the code sent to your phone','Security question','Username','Passcode','Your PIN','Two-factor authentication','Verification code','One‑time password','Enter OTP','Sign in']){
    const page={heading:'Continue',fields:[{type:'text',title,options:[]}]}
    assert.deepEqual(screen('snap',page,live,today()),login())
    assert.deepEqual(planPage(c,live,page),login())
    assert.throws(()=>learn(template,'snap','Continue',[{title,id:'alias'}],today()))
    assert.deepEqual(await inspect({url:async()=>portal,playwright:{evaluate:async()=>page}}),{authenticationRequired:true})
  }
  for(const field of [{type:'password'},{title:'Code',autocomplete:'one-time-code'}]){
    assert.deepEqual(planPage(c,live,{heading:'Account',fields:[field]}),login())
  }
  assert.equal(screen('snap',{heading:'Address',fields:[{title:'Enter ZIP code',type:'text'}]},live,today()).step,'ask-inline')
})
test('expired login requires account verification again',()=>{
  const a=applicant(),tab={}
  a.bind(tab,true)
  a.setup(tab,{loggedIn:true,linked:true})
  assert.deepEqual(a.step(tab,'snap',live,today(),{authenticationRequired:true}),login())
  assert.equal(a.step(tab,'snap',live,today()).step,'verify-account')
  assert.equal(next('snap').actor,'ChatGPT')
  assert.equal(nextStep(c,{...live,authenticated:false}).actor,'ChatGPT')
  assert.equal(nextStep(c,{...live,challenge:true}).step,'secure-login')
  assert.equal(nextStep(c,{...live,matched:false}).step,'verify-account')
})
