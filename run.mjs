import {login} from './src/auth.mjs'
import {agenda} from "./assist.mjs"
import {mkdirSync,readFileSync,writeFileSync,renameSync,unlinkSync,existsSync,lstatSync,realpathSync} from 'node:fs'
import {resolve,dirname} from 'node:path'
import {fileURLToPath} from 'node:url'
import {createCipheriv,createDecipheriv,randomBytes,scryptSync} from 'node:crypto'
import {service,search,routeSet} from './services.mjs'
import {append,start,project,scope,hash,key,day,requireThat,nextStep,intake,today} from './case.mjs'
import {planPage} from './draft.mjs'

function seal(c,secret){
  const salt=randomBytes(16),iv=randomBytes(12)
  const cipher=createCipheriv('aes-256-gcm',scryptSync(secret,salt,32),iv)
  return Buffer.concat([salt,iv,cipher.update(JSON.stringify(c)),cipher.final(),cipher.getAuthTag()])
}
function unseal(buf,secret){
  const decipher=createDecipheriv('aes-256-gcm',scryptSync(secret,buf.subarray(0,16),32),buf.subarray(16,28))
  decipher.setAuthTag(buf.subarray(-16))
  return JSON.parse(Buffer.concat([decipher.update(buf.subarray(28,-16)),decipher.final()]))
}
export function run(home,secret,cmd,alias,input={}){
  requireThat(typeof secret==='string'&&secret.length>=24&&home,'Provide a private folder and local key outside Git')
  const repo=dirname(fileURLToPath(import.meta.url))
  const dir=resolve(home)
  requireThat(!dir.startsWith(repo+'/')&&dir!==repo)
  mkdirSync(dir,{mode:0o700,recursive:true})
  requireThat(realpathSync(dir)===dir&&!(lstatSync(dir).mode&0o077),'Use a private folder (0700)')
  const path=resolve(dir,key(alias)+'.enc'),lock=path+'.lock'
  writeFileSync(lock,'',{flag:'wx',mode:0o600})
  try{
    const prior=existsSync(path)
    if(prior)requireThat(lstatSync(path).isFile())
    const init=cmd==='start'
    requireThat(init?!prior:prior,init?'Case exists':'Unknown case')
    let c=init?start(input.person,input.program,input.period,input.caseKey):unseal(readFileSync(path),secret)
    requireThat(c.version===1&&c.alias===alias||init)
    c.alias=alias
    const now=today()
    project(c,now)
    if(cmd==='record'){
      requireThat(input.event?.scope===scope(c)&&input.event.date<=now,'Verify scope or observation date')
      const changed=append(c,input.event)
      if(changed!==c)requireThat(input.revision===hash(c),'Reload before editing')
      c=changed
    }
    const meta={scope:scope(c),revision:hash(c),program:c.program,events:c.events.length}
    if(init||cmd==='record'){
      project(c,now)
      const tmp=path+'.'+randomBytes(8).toString('hex')
      writeFileSync(tmp,seal(c,secret),{mode:0o600,flag:'wx'})
      requireThat(hash(unseal(readFileSync(tmp),secret))===meta.revision)
      renameSync(tmp,path)
      requireThat(hash(unseal(readFileSync(path),secret))===meta.revision)
      return meta
    }
    if(cmd==='status'){
      const {facts,...rest}=project(c,now)
      return {...meta,...rest,fields:Object.fromEntries(Object.entries(facts).map(([k,v])=>[k,v.status]))}
    }
    if(cmd==='ask')return {...meta,...intake(c,now)}
    if(cmd==='agenda')return {...meta,...agenda(c,input,now)}
    if(cmd==='next')return {...meta,...nextStep(c,input,now)}
    if(cmd==='screen')return {...meta,...planPage(c,input.live,input.page,now,input.bindings)}
    throw Error('Unknown command')
  }finally{unlinkSync(lock)}
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  try{
    const [cmd,...args]=process.argv.slice(2)
    let result
    if(cmd==='login')result=login(args[0]||'accesshra')
    else if(cmd==='find')result=search(args.join(' ')).map(k=>[k,service(k).guide])
    else if(cmd==='route')result=routeSet(args)
    else result=run(process.env.E2_HOME,process.env.E2_KEY,cmd,args[0],
      ['ask','status'].includes(cmd)?{}:JSON.parse(readFileSync(0,'utf8')||'{}'))
    console.log(JSON.stringify(result,null,2))
  }catch(e){
    console.error('Stopped. Verify local key, case, field, active scope, date and revision. Check the saved status before retrying.')
    process.exitCode=1
  }
}
