import {credentialField,isAuth} from './auth.mjs'
// Pure planner. No network, browser state, file writes, or form submissions.
export function plan(data, program, date, skipped = []) {
  if (!Object.hasOwn(data.routes,program)) throw Error('Unknown route')
  const route=data.routes[program], questions=[], defaults={}, manual=[], review=[]
  const ids=[...new Set(route.groups.flatMap(g=>data.groups[g]))]
  for(const id of ids){
    const q=data.fields[id]
    if(!q) throw Error('Missing field '+id)
    if(q.manual||credentialField(q)){manual.push(id);continue}
    const a=data.answers[id]
    if(q.when){
      const parent=data.answers[q.when]
      if(parent?.value!==true||parent.status!=='confirmed'||data.fields[q.when].current&&parent.date!==date)continue
    }
    const present=a && a.value!=null && String(a.value).trim()!==''
    if(present && ['confirmed','observed'].includes(a.status) && a.source && a.date &&
      (!q.current || date===a.date)){
      defaults[id]=a.value
      continue
    }
    if(a) review.push(id)
    if(!skipped.includes(id)) questions.push({id,title:q.title,...(q.options?{options:q.options}:{})})
  }
  return {route,defaults,manual,review,questions:questions.slice(0,1),remaining:questions.length}
}
export function inline(batch) {
  return {questions:batch.questions.map(({id,...q})=>q)}
}
export function record(data,id,value,date,source,replace=false){
  if(!Object.hasOwn(data.fields,id)||data.fields[id].manual||credentialField(data.fields[id])||!source?.trim()||
    !/^\d{4}-\d{2}-\d{2}$/.test(date)||!['string','boolean','number'].includes(typeof value)||
    !String(value).trim()||/\b\d{3}[- ]?\d{2}[- ]?\d{4}\b/.test(String(value))) throw Error('Review privately')
  const opts=data.fields[id].options
  if(!Number.isFinite(Date.parse(date))||new Date(date).toISOString().slice(0,10)!==date||/^(skip|unknown|unsure)$/i.test(String(value).trim()))throw Error('Review answer')
  if(opts?.includes('Yes')&&opts.includes('No')?typeof value!=='boolean':opts&&!opts.includes(value))throw Error('Review choices')
  const prev=data.answers[id]
  const conflict=prev && (prev.value!==value || prev.status==='conflict') && !replace
  return {...data,answers:{...data.answers,[id]:{value,date,source,status:conflict?'conflict':'confirmed'}},
    history:[...(data.history||[]),...(prev?[{id,...prev}]:[])]}
}

// Call only with reviewed labels and categories, never raw DOM or account details.
export function learn(data,program,step,fields,date) {
  if(!Object.hasOwn(data.routes,program)||!step.trim()||!fields.length) throw Error('Missing route or screen')
  if(isAuth(step)||fields.some(credentialField))throw Error('Use secure browser sign-in')
  const next=structuredClone(data),route=next.routes[program]
  const group='screen_'+program+'_'+route.screens.length
  next.groups[group]=[]
  for(const {id,title,options,manual=false} of fields){
    if(!/^[a-z][a-zA-Z0-9_]{0,65}$/.test(id)||!title?.trim()||id==='constructor') throw Error('Invalid question')
    const protectedField=manual||/social security|\bssn\b|signature|certif(y|ication)|attest|password|security code|consent|account number|card number|\bCIN\b/i.test(title)
    if(Object.hasOwn(next.fields,id)){
      if(next.fields[id].title!==title||protectedField&&!next.fields[id].manual) throw Error('Review changed question')
    }else next.fields[id]={title,current:true,manual:protectedField,...(options?{options}:{})}
    next.groups[group].push(id)
  }
  const ids=next.groups[group]
  if(route.screens.some(s=>s.title===step&&JSON.stringify(s.fields)===JSON.stringify(ids))) return data
  route.screens.push({title:step,fields:ids,date})
  route.groups.unshift(group)
  return next
}
