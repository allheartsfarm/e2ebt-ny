import test from 'node:test'
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {summarize, mask, readRecords, saveNotice} from './src/hra-records.mjs'

test('rows become names, statuses, dates and due dates, with private numbers masked', () => {
  const r = summarize('documents', {heading: 'Required Documents', rows: [
    {headers: ['Document', 'Status', 'Due Date'], cells: ['Proof of identity', 'Required', '12/20/2026'], open: 0},
    {headers: [], cells: ['W-113K Notice 12/01/2026 Due by 12/11/2026 case 001234567A']},
  ]})
  assert.deepEqual(r.items[0], {name: 'Proof of identity', status: 'Required', date: null, due: '12/20/2026', open: 0})
  assert.equal(r.items[1].due, '12/11/2026')
  assert.equal(mask('CIN AB12345C case 0012345678 ssn 123-45-6789'), 'CIN [private] case [private] ssn [private]')
  assert.deepEqual(summarize('notices', {authenticationRequired: true}), {step: 'secure-login'})
})

test('saving a notice needs approval for that exact notice, from a download or a new tab', async () => {
  await assert.rejects(saveNotice({}, {action: 'save-notice', open: 1, name: 'A'}, {open: 2, name: 'A'}, '/tmp/x.pdf'), /approve/)
  const {readFileSync, rmSync, writeFileSync} = await import('node:fs')
  const portal = 'https://a069-access.nyc.gov/accesshra/notices'
  const never = () => new Promise(() => {})
  const fake = ({download, popupUrl, body = '%PDF-1.4'}) => ({
    url: () => portal,
    locator: () => ({count: async () => 1, click: async () => {}}),
    waitForEvent: () => download ? Promise.resolve({saveAs: async d => writeFileSync(d, body)}) : never(),
    context: () => ({
      waitForEvent: () => popupUrl ? Promise.resolve({url: () => popupUrl, waitForLoadState: async () => {}, close: async () => {}}) : never(),
      request: {get: async () => ({ok: () => true, body: async () => Buffer.from(body)})},
    }),
  })
  const notice = {open: 0, name: 'Appointment notice'}, ok = {action: 'save-notice', ...notice}
  const dest = `/tmp/e2ebt-test-notice-${process.pid}.pdf`
  await saveNotice(fake({download: true}), ok, notice, dest)
  assert.match(readFileSync(dest, 'utf8'), /^%PDF/)
  await saveNotice(fake({popupUrl: 'https://a069-access.nyc.gov/accesshra/n1.pdf'}), ok, notice, dest)
  assert.match(readFileSync(dest, 'utf8'), /^%PDF/)
  rmSync(dest)
  await assert.rejects(saveNotice(fake({popupUrl: 'https://evil.example/n1.pdf'}), ok, notice, dest), /outside ACCESS HRA/)
  await assert.rejects(saveNotice(fake({popupUrl: portal, body: '<html>'}), ok, notice, dest), /did not return a PDF/)
})

let chromium
try { ({chromium} = createRequire(import.meta.url)('playwright')) } catch {}
test('reads Documents sub-tabs and E-Notices from a portal-shaped page', {skip: !chromium && 'Playwright not installed'}, async () => {
  const browser = await chromium.launch()
  const page = await browser.newPage()
  const nav = `<nav><a href="/accesshra/docs">Documents</a><a href="/accesshra/notices">E-Notices</a></nav>`
  const pages = {
    home: `${nav}<main><h1>Home</h1></main>`,
    docs: `${nav}<main><h1>Documents</h1><a href="/accesshra/uploaded">Uploaded Documents</a><table><thead><tr><th>Document</th><th>Status</th><th>Due Date</th></tr></thead><tbody><tr><td>Proof of address</td><td>Required</td><td>12/20/2026</td></tr></tbody></table></main>`,
    uploaded: `${nav}<main><h1>Uploaded Documents</h1><table><thead><tr><th>Document Name</th><th>Uploaded Date</th><th>Status</th></tr></thead><tbody><tr><td>Lease</td><td>12/02/2026</td><td>Indexed</td></tr></tbody></table></main>`,
    notices: `${nav}<main><h1>E-Notices</h1><table><thead><tr><th>Notice</th><th>Date Sent</th><th>Status</th></tr></thead><tbody><tr><td>Appointment notice</td><td>12/05/2026</td><td>Unread</td><td><a href="#">View</a></td></tr></tbody></table></main>`,
  }
  await page.route('https://a069-access.nyc.gov/**', route => {
    const name = new URL(route.request().url()).pathname.split('/').pop()
    route.fulfill({contentType: 'text/html', body: pages[name] || pages.home})
  })
  await page.goto('https://a069-access.nyc.gov/accesshra/home')
  const r = await readRecords(page)
  assert.equal(r.documents[0].items[0].name, 'Proof of address')
  assert.equal(r.documents[1].tab, 'Uploaded Documents')
  assert.deepEqual(r.documents[1].items[0], {name: 'Lease', status: 'Indexed', date: '12/02/2026', due: null})
  assert.equal(r.notices.items[0].status, 'Unread')
  assert.equal(typeof r.notices.items[0].open, 'number')
  await browser.close()
})
