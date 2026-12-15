import {login,authPage} from './auth.mjs'
import template from './hra-blank.json' with {type:'json'}
import {record,learn} from './hra-flow.mjs'
import {next} from './hra-next.mjs'
import {screen} from './hra-screen.mjs'
export function applicant(){
  let data=structuredClone(template),session,profileChecked=false
  const tracking={requests:[],events:[],notices:[]}
  function verify(tab){
    if(!session||session!==tab)throw Error('Verify applicant and session first')
  }
  return {
    bind(tab,matched){
      if(!tab||matched!==true||session&&session!==tab)throw Error('Use a separate applicant session')
      session=tab
    },
    setup(tab,{account,loggedIn,linked,prior,identityRequired}={}){
      verify(tab)
      profileChecked=false
      if(account===false)return {step:'applicant-register'}
      if(loggedIn!==true)return login()
      if(identityRequired)return {step:'private-case-match'}
      if(linked!==true&&typeof prior!=='boolean')return {step:'ask-inline',form:{questions:[structuredClone(data.fields.priorHra)].map(({title,options})=>({title,options}))}}
      if(linked!==true&&prior)return {step:'private-case-match'}
      profileChecked=true
      return {step:'check-applications'}
    },
    answer(tab,key,value,date,replace=false){
      verify(tab)
      if(!profileChecked)throw Error('Finish account setup')
      if(typeof value==='string'&&/^(skip|unknown|unsure)$/i.test(value.trim()))return
      const choices=data.fields[key]?.options
      if(choices?.includes('Yes')&&choices.includes('No')&&typeof value!=='boolean')throw Error('Confirm yes or no')
      data=record(data,key,value,date,'Applicant confirmation',replace)
    },
    learn(tab,...args){verify(tab);if(!profileChecked)throw Error('Finish account setup');data=learn(data,...args)},
    step(tab,id,state,date,observation){
      verify(tab)
      if(state.authenticated!==true||authPage(observation)){profileChecked=false;return login()}
      if(!profileChecked)return {step:'verify-account'}
      return observation?screen(id,observation,state,date,data):next(id,state,date,data)
    },
    snapshot(tab){verify(tab);return structuredClone({data,tracking})},
    clear(){session=undefined;profileChecked=false;data=structuredClone(template);for(const list of Object.values(tracking))list.length=0}
  }
}
