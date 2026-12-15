// Read-only reading of the applicant's own ACCESS HRA Documents (required, suggested,
// uploaded) and E-Notices pages, for that applicant's private chat only.
//
// Unlike hra-screen.mjs (which reads question labels only), this reads what is listed on
// these pages, because the applicant asked for it. Output is private: keep it in CASE_HOME
// or in the chat, never in Git, and never pass it to another person or account.
// Notice PDFs are saved only with an approval that names the exact notice.
import {onPortal} from './auth.mjs'

export const PAGES = {
  documents: /^documents$/i,
  notices: /^e-?notices$/i,
}
const SUBTABS = /required|suggested|upload|submitted|my documents|received|history/i

// Runs inside the page. Collects tables and list rows from the main region as text,
// plus which rows have a view or download control (by index, never the URL).
export function collect() {
  const clean = x => (x || '').replace(/\s+/g, ' ').trim()
  const visible = e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden'
  if ([...document.querySelectorAll('input[type=password],input[autocomplete~="one-time-code"]')].some(visible))
    return {authenticationRequired: true}
  const root = document.querySelector('main,[role=main]')
  if (!root) return {blocked: 'No main region'}
  const heading = clean(root.querySelector('h1,h2')?.innerText)
  const opener = el => [...el.querySelectorAll('a,button,[role=button],[role=link]')].filter(visible)
    .find(a => /view|download|open|pdf|notice|letter/i.test(clean(a.innerText || a.getAttribute('aria-label') || a.title)))
  const rows = []
  let n = 0
  for (const table of root.querySelectorAll('table')) {
    if (!visible(table)) continue
    let headers = [...table.querySelectorAll('thead th')].map(th => clean(th.innerText))
    const body = [...table.querySelectorAll('tbody tr, tr')].filter(tr => tr.querySelector('td'))
    if (!headers.length) headers = [...(table.querySelector('tr')?.querySelectorAll('th') || [])].map(th => clean(th.innerText))
    for (const tr of body) {
      if (!visible(tr)) continue
      const cells = [...tr.querySelectorAll('td')].map(td => clean(td.innerText))
      const row = {cells, headers}
      const o = opener(tr)
      if (o) { o.dataset.e2Open = String(n); row.open = n++ }
      rows.push(row)
    }
  }
  if (!rows.length) {
    for (const item of root.querySelectorAll('[role=listitem], li, .card, [class*=card], [class*=notice-item]')) {
      if (!visible(item) || item.querySelector('[role=listitem], li')) continue
      const text = clean(item.innerText)
      if (!text || text.length > 600) continue
      const row = {cells: [text], headers: []}
      const o = opener(item)
      if (o) { o.dataset.e2Open = String(n); row.open = n++ }
      rows.push(row)
    }
  }
  const empty = /no (documents|notices|records|items)|nothing to show|you have no/i.test(root.innerText)
  return {heading, rows, empty, loading: !heading || !!root.querySelector('[aria-busy=true]')}
}

const DATE = /\b\d{1,2}\/\d{1,2}\/\d{2,4}\b|\b\d{4}-\d{2}-\d{2}\b|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? \d{1,2},? \d{4}\b/i
const STATUS = /\b(required|requested|pending|received|accepted|rejected|approved|denied|under review|in review|indexed|uploaded|submitted|missing|unread|read|new|overdue)\b/i
// Hide numbers that could be case numbers, CINs or SSNs.
export const mask = s => s.replace(/\b\d{3}-?\d{2}-?\d{4}\b|\b[A-Z]{2}\d{5}[A-Z]\b|\b\d{7,}[A-Za-z]?\b/g, '[private]')

// Turns collected rows into {name, status, date, due, open}.
export function summarize(kind, page) {
  if (page?.authenticationRequired) return {step: 'secure-login'}
  if (page?.blocked || page?.loading) return {step: 'inspect-again'}
  const items = (page.rows || []).map(({cells, headers, open}) => {
    const by = re => { const i = headers.findIndex(h => re.test(h)); return i >= 0 ? cells[i] || null : undefined }
    const all = cells.join(' | ')
    const dates = all.match(new RegExp(DATE.source, 'gi')) || []
    const item = {
      name: mask(by(/document|name|type|title|notice|subject|description/i) || cells.find(c => c && !DATE.test(c) && !STATUS.test(c)) || all),
      status: by(/status|state/i) || all.match(STATUS)?.[0] || null,
      date: by(/^(?!.*due)(?=.*(date|uploaded|received|sent|issued|created))/i) ?? (headers.length ? null : dates[0]) ?? null,
      due: by(/due|deadline|by when|return by/i) || (/(due|by|deadline)/i.test(all) ? dates.at(-1) : null) || null,
    }
    if (open !== undefined) item.open = open
    return item
  })
  return {kind, heading: page.heading, empty: !items.length && !!page.empty, items}
}

async function clickByName(page, re) {
  for (const role of ['tab', 'link', 'button', 'menuitem']) {
    const loc = page.getByRole(role, {name: re})
    if (await loc.count()) { await loc.first().click(); await page.waitForLoadState('domcontentloaded').catch(() => {}); return true }
  }
  return false
}

async function read(page, kind) {
  if (!onPortal(page.url())) throw Error('Check official origin')
  const result = summarize(kind, await page.evaluate(collect))
  if (!onPortal(page.url())) throw Error('Origin changed')
  return result
}

// Reads the Documents page (and its required, suggested and uploaded sub-tabs) and
// E-Notices from a signed-in Playwright page. Never types, uploads or submits.
export async function readRecords(page) {
  if (!onPortal(page.url())) return {step: 'stop-check-origin'}
  const out = {checkedAt: new Date().toISOString(), documents: [], notices: null}
  if (await clickByName(page, PAGES.documents)) {
    const first = await read(page, 'documents')
    if (first.step) return first
    out.documents.push(first)
    const tabs = page.locator('main [role=tab], main a, main button')
    const labels = [...new Set((await tabs.allInnerTexts()).map(t => t.trim()).filter(t => SUBTABS.test(t) && t.length < 60))]
    for (const label of labels) {
      if (out.documents.some(d => d.heading === label)) continue
      if (await clickByName(page, new RegExp(`^${label.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}$`, 'i'))) {
        const r = await read(page, 'documents')
        if (r.step) return r
        out.documents.push({...r, tab: label})
      }
    }
  } else out.documents = null
  if (await clickByName(page, PAGES.notices)) {
    const r = await read(page, 'notices')
    if (r.step) return r
    out.notices = r
  }
  return out
}

// Saves one notice PDF into a private folder. approval must be the applicant's yes for
// this notice: {action: 'save-notice', open: N, name: '...'} matching the current list.
export async function saveNotice(page, approval, notice, dest) {
  if (approval?.action !== 'save-notice' || approval.open !== notice?.open || approval.name !== notice?.name)
    throw Error('Ask the applicant to approve saving this exact notice')
  if (!onPortal(page.url())) throw Error('Check official origin')
  const control = page.locator(`[data-e2-open="${notice.open}"]`)
  if (await control.count() !== 1) throw Error('The notice list changed. Read it again.')
  // HRA may send the PDF as a download or open it in a new tab.
  const download = page.waitForEvent('download', {timeout: 30000}).then(d => ({download: d}))
  const popup = page.context().waitForEvent('page', {timeout: 30000}).then(p => ({popup: p}))
  download.catch(() => {}); popup.catch(() => {})
  await control.click()
  const got = await Promise.race([download, popup])
  if (got.download) await got.download.saveAs(dest)
  else {
    await got.popup.waitForLoadState('domcontentloaded').catch(() => {})
    const url = got.popup.url()
    if (!onPortal(url)) { await got.popup.close(); throw Error('The notice opened outside ACCESS HRA. Stop and check.') }
    const res = await page.context().request.get(url)
    const body = await res.body()
    await got.popup.close()
    if (!res.ok() || body.subarray(0, 4).toString() !== '%PDF') throw Error('That did not return a PDF. Save it by hand.')
    const {writeFileSync} = await import('node:fs')
    writeFileSync(dest, body, {mode: 0o600})
  }
  return {saved: dest, next: 'python3 notice.py ' + dest}
}
