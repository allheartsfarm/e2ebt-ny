// Stay signed in to portals on the applicant's own computer.
//
//   node signin.mjs list
//   node signin.mjs open accesshra     # a browser window opens; the applicant signs in and does the phone code
//   node signin.mjs status accesshra   # is the saved sign-in still good?
//   node signin.mjs forget accesshra   # delete the saved sign-in
//
// Each portal keeps its own browser profile in E2_BROWSER (default ~/.e2ebt-browser/PORTAL),
// readable only by the applicant's account. This script never reads, types, stores or prints a
// password, code or cookie: the applicant signs in on the portal's own page, and later scripts reuse
// the saved browser session with session(PORTAL). When a portal asks again (sessions expire, phone
// codes recur), run open again. In ChatGPT, use the browser's secure sign-in instead (see AGENTS.md).
// Needs Playwright on the applicant's computer: npm install playwright && npx playwright install chromium
import {mkdirSync, rmSync, existsSync, readFileSync} from 'node:fs'
import {homedir} from 'node:os'
import {join, dirname} from 'node:path'
import {fileURLToPath} from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
export const portals = JSON.parse(readFileSync(join(here, 'portals.json'), 'utf8'))

export function profileDir(id) {
  if (!Object.hasOwn(portals, id)) throw new Error(`Unknown portal ${id}. Try: ${Object.keys(portals).join(', ')}`)
  const root = process.env.E2_BROWSER || join(homedir(), '.e2ebt-browser')
  if (root.startsWith(here)) throw new Error('Keep browser profiles outside the repository')
  return join(root, id)
}

// Signed in means we landed on the portal's own origin, away from its sign-in pages, with no password box.
export async function signedIn(page, portal) {
  const url = new URL(page.url())
  if (!portal.origins.some(o => url.origin === o)) return false
  if (portal.signInPaths.some(p => url.pathname.toLowerCase().includes(p))) return false
  return (await page.locator('input[type=password]').count()) === 0
}

async function browser(id, headless) {
  let chromium
  try { ({chromium} = await import('playwright')) } catch {
    throw new Error('Install Playwright on this computer first: npm install playwright && npx playwright install chromium')
  }
  const dir = profileDir(id)
  mkdirSync(dir, {recursive: true, mode: 0o700})
  return chromium.launchPersistentContext(dir, {headless})
}

export async function session(id, {headless = true} = {}) {
  const portal = portals[id]
  const context = await browser(id, headless)
  const page = context.pages()[0] ?? await context.newPage()
  await page.goto(portal.home, {waitUntil: 'domcontentloaded'})
  return {context, page, signedIn: await signedIn(page, portal)}
}

async function main([op, id]) {
  if (op === 'list') {
    for (const [key, p] of Object.entries(portals)) console.log(`${key.padEnd(12)} ${p.name}`)
    return
  }
  if (op === 'forget') {
    const dir = profileDir(id)
    if (existsSync(dir)) rmSync(dir, {recursive: true})
    console.log(`Saved sign-in for ${id} removed`)
    return
  }
  if (op === 'status') {
    const s = await session(id)
    console.log(s.signedIn ? `${id}: signed in` : `${id}: needs sign-in (run: node signin.mjs open ${id})`)
    await s.context.close()
    return
  }
  if (op === 'open') {
    const portal = portals[id]
    const s = await session(id, {headless: false})
    if (s.signedIn) {
      console.log(`${id}: already signed in`)
      await s.context.close()
      return
    }
    console.log(`Sign in to ${portal.name} in the window that opened, including any phone or email code.`)
    console.log('Nothing you type is read by this script. Close the window when you are done.')
    const deadline = Date.now() + 15 * 60 * 1000
    while (Date.now() < deadline && s.context.pages().length) {
      const page = s.context.pages().at(-1)
      if (await signedIn(page, portal).catch(() => false)) {
        console.log(`${id}: signed in and saved on this computer`)
        break
      }
      await new Promise(r => setTimeout(r, 2000))
    }
    await s.context.close().catch(() => {})
    return
  }
  console.log('node signin.mjs list | open PORTAL | status PORTAL | forget PORTAL')
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  main(process.argv.slice(2)).catch(e => { console.error(e.message); process.exit(1) })
}
