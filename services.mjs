import blank from './src/hra-blank.json' with {type:'json'}
import checks from './checkpoints.json' with {type:'json'}

export const official = {
  channels:'https://www.nyc.gov/site/hra/help/access-hra-frequently-asked-questions.page',
  mobile:'https://www.nyc.gov/site/hra/help/accesshramobile.page',
  snapPaper:'https://www.nyc.gov/site/hra/help/snap-application-documents.page',
  emergency:'https://access.nyc.gov/programs/one-shot-deal/',
  screening:'https://access.nyc.gov/',
  centers:'https://www.nyc.gov/site/hra/locations/job-locations-and-service-centers.page'
}
const aliases = {
  'food stamps':'snap', 'cash assistance':'cash', 'ca':'cash', 'one shot deal':'one-shot',
  'emergency cash':'one-shot','storage fees':'storage','medicare savings program':'msp',
  '2010e':'supportive','2010 e':'supportive','supportive housing':'supportive',
  'cityfheps application':'city-initial','cityfheps renewal':'cityfheps',
  'fair fares nyc':'fair-fares','snap renewal':'recertify','cash renewal':'ca-renew',
  'medicaid renewal':'ma-renew','restaurant allowance':'restaurant','fair fares renewal':'ff-renew',
  'homebase':'service-dir712','child support application':'cs-enroll',
  'cash snap medicaid':'bundle','reasonable accommodation':'service-dir913'
}
const normal=s=>s.trim().toLowerCase().replace(/[- +&/]+/g,' ')
export function search(query=''){
  const q=normal(query)
  const all=Object.keys(blank.routes)
  if(q==='cityfheps')return ['city-initial','cityfheps','good-cause']
  if(Object.hasOwn(aliases,q))return [aliases[q]]
  const hit=all.find(id=>normal(id)===q)
  if(hit)return [hit]
  return all.filter(id=>{
    const r=blank.routes[id],text=normal([id,r.section,r.guide,...r.path].join(' '))
    return q.split(' ').every(w=>text.includes(w))
  })
}
const proof={
  cash:['identity','residence or current living situation','household','income and resources','expenses'],
  snap:['food household','income and expenses','identity','residence'],
  medicaid:['coverage status','household and income','application channel'],
  msp:['Medicare coverage','income'],heap:['heating arrangements','utility bill or rent evidence'],
  cooling:['current application window','cooling need'], 'fair-fares':['current enrollment','residency and income'],
  cityfheps:['renewal notice','lease and rent changes','household and income changes'],
  'one-shot':['emergency and amount','itemized bill','future payment plan'],
  storage:['inventory','unit dimensions','facility ledger','payoff deadline','auction or hold notice'],
  arrears:['rent ledger','housing notice'],utilities:['utility statement','shutoff date'],
  moving:['moving costs and estimates'],repairs:['repair estimates'],restaurant:['cooking access and start date'],
  pregnancy:['requested proof per notice'],crisis:['time-sensitive expenses'],
  'cs-enroll':['safe contact arrangements'],'cs-forms':['requested form and deadline'],
  supportive:['approved provider','referral status'], 'city-initial':['referral pathway','housing specialist']
}
const family={
  bundle:['cash','snap','medicaid'],recertify:['snap'],periodic:['snap'],change:['snap'],
  'ca-renew':['cash'],'ca-change':['cash'],'ma-renew':['medicaid'],'ff-renew':['fair-fares'],
  'good-cause':['cityfheps'],people:['cash'],childcare:['cash'],residence:['cash'],income:['cash']
}
export function service(id){
  if(!Object.hasOwn(blank.routes,id))throw Error('Choose a known route')
  const r=blank.routes[id]
  const program=['apply','grant','change','renew'].includes(r.kind)
  const channel=!program?r.kind:r.section==='Child Support'?'child-support-app':'access-hra'
  const components=family[id]||[id]
  const candidateProof=[...new Set(components.flatMap(k=>proof[k]||[]))]
  const related=id==='cash'?['bundle','snap','medicaid']:id==='bundle'?components:
    ['snap','medicaid'].includes(id)?['bundle','cash']:r.kind==='grant'?['one-shot']:
    id==='one-shot'?Object.keys(blank.routes).filter(k=>blank.routes[k].kind==='grant'):[]
  const alternative=['snap','recertify'].includes(id)?official.snapPaper:
    r.kind==='grant'||id==='one-shot'?official.emergency:official.centers
  return {id,kind:r.kind,section:r.section,channel,path:r.path,guide:r.guide,source:r.source,
    activeCA:!!r.requiresActiveCA||r.kind==='grant',program,components,related,
    candidateProof,checklist:checks[id]||[],alternative,questions:[...new Set(
      [...r.groups,...(id==='bundle'?['food']:[])].flatMap(g=>blank.groups[g])
    )],verifyAtUse:true}
}
export function routeSet(ids){
  if(!ids.length)throw Error('Choose an application')
  const unique=[...new Set(ids)],routes=unique.map(service)
  const overlaps=routes.flatMap((r,i)=>routes.slice(i+1).filter(other=>
    r.related.includes(other.id)||other.related.includes(r.id)||
    other.components.some(k=>r.components.includes(k))).map(other=>[r.id,other.id]))
  return {routes,overlaps,ask:overlaps.length?'Review potential overlap before choosing which filing to prepare.':null}
}
