// Read-only lookups over the toolkit's public data: needs map, process models,
// paperwork catalog and form fillers. Nothing here stores or accepts personal data.
import {readFileSync, readdirSync} from 'node:fs'
import {join, dirname} from 'node:path'
import {fileURLToPath} from 'node:url'

const ROOT = process.env.E2EBT_ROOT || join(dirname(fileURLToPath(import.meta.url)), '..', '..')
const read = p => JSON.parse(readFileSync(join(ROOT, p), 'utf8'))

export const graph = read('needs/graph.json')
export const catalog = read('paperwork/catalog.json')
export const processes = Object.fromEntries(readdirSync(join(ROOT, 'processes/specs'))
  .filter(f => f.endsWith('.json')).map(f => read(`processes/specs/${f}`)).map(p => [p.id, p]))
export const fillers = Object.fromEntries(readdirSync(join(ROOT, 'library'))
  .filter(f => f.endsWith('.json')).map(f => read(`library/${f}`)).map(f => [f.id, f]))

// Refuse input that looks like an identifier, so nobody sends personal data by mistake.
const PERSONAL = /[\w.+-]+@[\w-]+\.[\w.]+|\b\d{3}-?\d{2}-?\d{4}\b|\b[A-Z]{2}\d{5}[A-Z]\b|\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b/
export function guard(...values) {
  for (const v of values.flat()) {
    if (typeof v === 'string' && PERSONAL.test(v))
      throw Error('This looks like personal information (an email, phone, SSN or case number). Remove it and describe the need in general words.')
  }
}

const tokens = s => (s.toLowerCase().match(/[a-z0-9()]+/g) || [])
const byNeed = Object.fromEntries(graph.needs.map(n => [n.id, n]))

// Same ranking as needs.py find: phrases count more than single words.
export function findNeeds(text) {
  const low = ' ' + tokens(text).join(' ') + ' '
  return graph.needs.map((n, i) => {
    let score = 0
    for (const w of n.words) {
      const phrase = ' ' + tokens(w).join(' ') + ' '
      if (low.includes(phrase)) score += phrase.trim().includes(' ') ? 2 : 1
    }
    return {n, i, score}
  }).filter(x => x.score).sort((a, b) => b.score - a.score || a.i - b.i).map(x => x.n)
}

// Same as needs.py related.
export function related(asked, {have = [], yes = [], no = [], limit = 3} = {}) {
  for (const a of asked) if (!byNeed[a]) throw Error(`Unknown need ${a}. Known: ${Object.keys(byNeed).join(', ')}`)
  const out = new Map(), haveS = new Set(have), yesS = new Set(yes), noS = new Set(no)
  graph.links.forEach((l, order) => {
    if (!asked.includes(l.from) || asked.includes(l.to) || haveS.has(l.to)) return
    const when = l.when || []
    if (when.some(s => noS.has(s))) return
    const t = byNeed[l.to]
    if (!out.has(l.to)) out.set(l.to, {need: l.to, name: t.name, offer: t.offer, processes: t.processes, because: [], askFirst: [], order})
    const item = out.get(l.to)
    item.because.push({from: l.from, why: l.why})
    for (const s of when.filter(s => !yesS.has(s)).sort()) {
      const q = graph.situations[s]
      if (!item.askFirst.includes(q)) item.askFirst.push(q)
    }
  })
  for (const item of out.values()) {
    const conditional = graph.links.filter(l => asked.includes(l.from) && l.to === item.need)
      .every(l => (l.when || []).some(s => !yesS.has(s)))
    if (!conditional) item.askFirst = []
  }
  const ranked = [...out.values()].sort((a, b) =>
    b.because.length - a.because.length || Number(!!a.askFirst.length) - Number(!!b.askFirst.length) || a.order - b.order)
  return ranked.slice(0, limit || undefined).map(({order, ...x}) => x)
}

export function searchProcesses(text) {
  const words = tokens(text)
  return Object.values(processes).map(p => {
    const hay = tokens([p.title, p.summary, p.category, ...(p.agencies || [])].join(' '))
    return {p, score: words.filter(w => hay.includes(w)).length}
  }).filter(x => x.score).sort((a, b) => b.score - a.score).slice(0, 8)
    .map(({p}) => ({id: p.id, title: p.title, summary: p.summary}))
}

export function getProcess(id, role) {
  const p = processes[id]
  if (!p) throw Error(`Unknown process ${id}. Use search_processes first.`)
  const roles = Object.fromEntries(p.roles.map(r => [r.id, r.name]))
  const steps = (p.steps || []).filter(s => !role || (roles[s.role] || s.role || '').toLowerCase().includes(role.toLowerCase()))
    .map(s => {
      const out = {id: s.id, who: roles[s.role] || s.role, name: s.name, type: s.type}
      for (const k of ['to', 'note', 'route', 'process', 'portal', 'form', 'timer', 'deadline']) if (s[k] !== undefined) out[k] = s[k]
      return out
    })
  const {pools, ...rest} = p
  return {...rest, roles: p.roles.map(r => r.name), steps}
}

const entry = e => ({id: e.id, number: e.number || null, title: e.title, issuer: e.issuer, kind: e.kind, who: e.who,
  urls: e.urls || [], status: e.status, notes: e.notes || null, filler: e.filler || null})

export function paperwork({need, process: proc}) {
  let ids = new Set(), procs = new Set()
  if (need) {
    const n = byNeed[need]
    if (!n) throw Error(`Unknown need ${need}`)
    ;(n.paperwork || []).forEach(x => ids.add(x)); n.processes.forEach(x => procs.add(x))
  }
  if (proc) {
    if (!processes[proc]) throw Error(`Unknown process ${proc}`)
    procs.add(proc)
  }
  return catalog.filter(e => ids.has(e.id) || (e.processes || []).some(p => procs.has(p))).map(entry)
}

export function getForm(id) {
  const q = id.toLowerCase()
  const e = catalog.find(x => x.id === q || x.filler === q || (x.number || '').toLowerCase() === q)
  const f = fillers[e?.filler || id]
  if (!e && !f) throw Error(`Unknown form ${id}`)
  const out = e ? entry(e) : {id, title: f.title}
  if (f) {
    out.fillerNotes = f.notes
    out.boxes = (f.fields || []).map(x => ({label: x.label || x.name || x.widget, key: x.key || x.shared || null, page: x.page}))
      .filter(x => x.label)
    out.leftForPeople = 'Signatures, initials, dates signed, attestations, consents and other people\'s sections are never filled.'
  }
  return out
}
