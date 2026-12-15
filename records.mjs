// Read the applicant's own ACCESS HRA documents, uploads and E-Notices, on their own computer.
//
//   node signin.mjs open accesshra        # once: the applicant signs in on HRA's page
//   node records.mjs PERSON               # list documents and notices -> CASE_HOME/PERSON/hra-records.json
//   node records.mjs PERSON save N        # save notice N (the applicant said yes to that one) and read it
//
// Output stays in CASE_HOME (default ~/.e2ebt-documents), outside Git. Nothing is typed,
// uploaded or submitted. In ChatGPT's agent browser, follow "Reading HRA documents and
// notices" in AGENTS.md instead.
import {mkdirSync, writeFileSync, readFileSync, existsSync} from 'node:fs'
import {homedir} from 'node:os'
import {join, resolve, dirname} from 'node:path'
import {fileURLToPath} from 'node:url'
import {execFileSync} from 'node:child_process'
import {session} from './signin.mjs'
import {readRecords, saveNotice} from './src/hra-records.mjs'

const here = dirname(fileURLToPath(import.meta.url))
const ID = /^[A-Za-z0-9][\w-]*$/

export function caseDir(person) {
  if (!ID.test(person || '')) throw Error('Use a short alias for the person, like "me" or "client1"')
  const root = resolve(process.env.CASE_HOME || join(homedir(), '.e2ebt-documents'))
  if (root.startsWith(here)) throw Error('Keep CASE_HOME outside the repository')
  const dir = join(root, person)
  mkdirSync(dir, {recursive: true, mode: 0o700})
  return dir
}

async function main([person, op, n]) {
  const dir = caseDir(person)
  const s = await session('accesshra', {headless: false})
  try {
    if (!s.signedIn) { console.log('Not signed in. Run: node signin.mjs open accesshra'); return }
    const records = await readRecords(s.page)
    if (records.step) { console.log(records.step); return }
    if (op === 'save') {
      const notice = records.notices?.items.find(i => i.open === Number(n))
      if (!notice) throw Error(`No notice ${n} with a view or download control`)
      const dest = join(dir, `notice-${new Date().toISOString().slice(0, 10)}-${n}.pdf`)
      const r = await saveNotice(s.page, {action: 'save-notice', open: notice.open, name: notice.name}, notice, dest)
      console.log(`Saved ${r.saved}`)
      try { console.log(execFileSync('python3', [join(here, 'notice.py'), dest], {encoding: 'utf8'})) } catch {}
      return
    }
    const file = join(dir, 'hra-records.json')
    writeFileSync(file, JSON.stringify(records, null, 1), {mode: 0o600})
    for (const d of records.documents || []) {
      console.log(`\n${d.tab || d.heading || 'Documents'}${d.empty ? ': none' : ''}`)
      for (const i of d.items) console.log(`  - ${i.name}${i.status ? ` [${i.status}]` : ''}${i.date ? ` ${i.date}` : ''}${i.due ? ` due ${i.due}` : ''}`)
    }
    if (records.notices) {
      console.log(`\nE-Notices${records.notices.empty ? ': none' : ''}`)
      for (const i of records.notices.items) console.log(`  ${i.open ?? '-'}. ${i.name}${i.date ? ` ${i.date}` : ''}${i.status ? ` [${i.status}]` : ''}`)
      console.log('\nTo save and read a notice: node records.mjs ' + person + ' save N')
    }
    console.log(`\nSaved privately: ${file}`)
  } finally { await s.context.close() }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  main(process.argv.slice(2)).catch(e => { console.error(e.message); process.exit(1) })
}
