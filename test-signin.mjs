import test from 'node:test'
import assert from 'node:assert/strict'
import {portals, signedIn, profileDir} from './signin.mjs'

const page = (url, passwords = 0) => ({url: () => url, locator: () => ({count: async () => passwords})})

test('signed in only on the portal itself, away from sign-in pages', async () => {
  const p = portals.accesshra
  assert.equal(await signedIn(page('https://a069-access.nyc.gov/accesshra/home'), p), true)
  assert.equal(await signedIn(page('https://a069-access.nyc.gov/accesshra/login'), p), false)
  assert.equal(await signedIn(page('https://a069-access.nyc.gov/accesshra/home', 1), p), false)
  assert.equal(await signedIn(page('https://evil.example/accesshra/home'), p), false)
})

test('profiles stay outside the repository and names are checked', () => {
  assert.throws(() => profileDir('nope'))
  process.env.E2_BROWSER = new URL('.', import.meta.url).pathname + 'profiles'
  assert.throws(() => profileDir('accesshra'))
  delete process.env.E2_BROWSER
  assert.match(profileDir('mychart'), /\.e2ebt-browser/)
})
