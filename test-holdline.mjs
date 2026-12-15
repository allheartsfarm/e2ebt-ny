// Hold line tests. No real calls: Twilio is faked.
import test from 'node:test'
import assert from 'node:assert/strict'
import {classify, confirms, checkNumber, plan, handle, signature, startHold} from './src/holdline.mjs'

const env = {TWILIO_ACCOUNT_SID: 'AC' + '0'.repeat(32), TWILIO_AUTH_TOKEN: 'test-token',
  TWILIO_FROM: '+15555550100', HOLDLINE_PUBLIC_URL: 'https://hold.example.org'}
const AGENCY = '+12125550123', ME = '+19175550188'

function fakeTwilio() {
  const calls = []
  const fetchImpl = async (url, init) => {
    calls.push({url, form: Object.fromEntries(new URLSearchParams(init.body))})
    return new Response(JSON.stringify({sid: 'CA' + 'f'.repeat(32), status: 'queued'}), {status: 201})
  }
  return {calls, fetchImpl}
}

async function post(link, params, opts, token = env.TWILIO_AUTH_TOKEN) {
  const sig = await signature(token, link, params)
  const req = new Request(link, {method: 'POST', headers: {'x-twilio-signature': sig,
    'content-type': 'application/x-www-form-urlencoded'}, body: new URLSearchParams(params).toString()})
  const res = await handle(req, env, opts)
  return {status: res.status, body: await res.text()}
}
const nextLink = (body, tag = 'action') => {
  const m = body.match(new RegExp(`${tag}="([^"]+)"`)) || body.match(/<Redirect[^>]*>([^<]+)</)
  return m[1].replace(/&amp;/g, '&')
}

test('classifies recordings and people', () => {
  assert.equal(classify('Your call is important to us. Please stay on the line.').kind, 'hold')
  assert.equal(classify('For English press 1. Para español oprima el 2.').kind, 'hold')
  assert.equal(classify('Thank you for calling DSS, my name is Maria, how can I help you?').kind, 'human')
  assert.equal(classify('Hello?').kind, 'human')
  assert.equal(classify('').kind, 'silence')
  assert.equal(classify('Hello this is the agent', ['hello this is the agent']).kind, 'hold')
  assert.equal(classify('la la la something something here').kind, 'unclear')
})

test('confirms only a reply from a person', () => {
  assert.equal(confirms('Yes, sure.'), true)
  assert.equal(confirms('', '1'), true)
  assert.equal(confirms(''), false)
  assert.equal(confirms('Please continue to hold.'), false)
  assert.equal(confirms('la la la la love you baby'), false)
})

test('checks phone numbers and plans without dialing', () => {
  assert.equal(checkNumber('(212) 555-0123', 'x'), AGENCY)
  assert.throws(() => checkNumber('555', 'x'))
  const p = plan({agency: AGENCY, me: ME, name: 'Sam', label: 'DSS', digits: 'ww1', maxMinutes: 999})
  assert.equal(p.timeLimit, 240 * 60)
  assert.throws(() => plan({agency: AGENCY, me: AGENCY}))
  assert.throws(() => plan({agency: AGENCY, me: ME, digits: '1;rm'}))
})

test('rejects webhooks without a valid Twilio signature', async () => {
  const {fetchImpl} = fakeTwilio()
  const link = 'https://hold.example.org/hold/agency/listen?j=e30'
  assert.equal((await post(link, {CallSid: 'CA1'}, {fetchImpl}, 'wrong-token')).status, 403)
})

test('waits on hold, confirms a person, calls the applicant and bridges', async () => {
  const {calls, fetchImpl} = fakeTwilio()
  let clock = 1_000_000
  const opts = {fetchImpl, now: () => clock}
  await startHold(env, {agency: AGENCY, me: ME, name: 'Sam', label: 'DSS', digits: 'ww1'}, fetchImpl)
  assert.equal(calls[0].form.To, AGENCY)
  assert.equal(calls[0].form.SendDigits, 'ww1')
  let link = calls[0].form.Url
  const agencySid = 'CA' + 'a'.repeat(32)

  let r = await post(link, {CallSid: agencySid}, opts)
  assert.match(r.body, /<Gather input="speech"/)
  link = nextLink(r.body)

  // Hold announcement: keep listening, remember it.
  r = await post(link, {CallSid: agencySid, SpeechResult: 'Your call is important to us'}, opts)
  assert.match(r.body, /agency%2Fheard|agency\/heard/)
  link = nextLink(r.body)

  // Silence: keep listening.
  r = await post(link, {CallSid: agencySid, SpeechResult: ''}, opts)
  link = nextLink(r.body)
  assert.equal(calls.length, 1)

  // A person picks up: the assistant introduces itself and asks them to hold.
  r = await post(link, {CallSid: agencySid, SpeechResult: 'DSS, this is Maria speaking, how can I help?'}, opts)
  assert.match(r.body, /automated assistant holding the line for Sam/)
  link = nextLink(r.body)

  // The person agrees: the applicant is called and the agency waits in a conference.
  r = await post(link, {CallSid: agencySid, SpeechResult: 'Okay sure.'}, opts)
  assert.match(r.body, /<Conference startConferenceOnEnter="false" endConferenceOnExit="true"/)
  assert.equal(calls.length, 2)
  assert.equal(calls[1].form.To, ME)
  const waitLink = nextLink(r.body, 'waitUrl')
  let meLink = calls[1].form.Url

  r = await post(waitLink, {CallSid: agencySid}, opts)
  assert.match(r.body, /Still connecting Sam/)

  r = await post(meLink, {CallSid: 'CA' + 'b'.repeat(32)}, opts)
  assert.match(r.body, /A person from DSS picked up/)
  r = await post(nextLink(r.body), {CallSid: 'CA' + 'b'.repeat(32), Digits: '1'}, opts)
  assert.match(r.body, /<Conference startConferenceOnEnter="true" endConferenceOnExit="true"/)
  assert.match(r.body, /hold-aaaaaaaaaaaa/)

  // If the applicant never joins, the agency is told and released after 3 minutes.
  clock += 181000
  await post(waitLink, {CallSid: agencySid}, opts)
  assert.equal(calls.at(-1).url.endsWith(`/Calls/${agencySid}.json`), true)
  assert.match(calls.at(-1).form.Twiml, /could not reach Sam/)
})

test('a recording that "answers" the probe is not bridged', async () => {
  const {calls, fetchImpl} = fakeTwilio()
  const opts = {fetchImpl, now: () => 5_000_000}
  await startHold(env, {agency: AGENCY, me: ME}, fetchImpl)
  let r = await post(calls[0].form.Url, {CallSid: 'CA1'}, opts)
  r = await post(nextLink(r.body), {CallSid: 'CA1', SpeechResult: 'Hello?'}, opts)
  assert.match(r.body, /Can you hold for them/)
  r = await post(nextLink(r.body), {CallSid: 'CA1', SpeechResult: 'Thank you for holding. Calls are answered in the order received.'}, opts)
  assert.match(r.body, /<Gather input="speech"/)
  assert.equal(calls.length, 1)
})

test('retries the applicant, then releases the agency', async () => {
  const {calls, fetchImpl} = fakeTwilio()
  const opts = {fetchImpl, now: () => 1}
  await startHold(env, {agency: AGENCY, me: ME, name: 'Sam'}, fetchImpl)
  let r = await post(calls[0].form.Url, {CallSid: 'CA1'}, opts)
  r = await post(nextLink(r.body), {CallSid: 'CA1', SpeechResult: 'Hi, my name is Joe.'}, opts)
  await post(nextLink(r.body), {CallSid: 'CA1', SpeechResult: 'yes'}, opts)
  for (let i = 0; i < 3; i++) await post(calls.at(-1).form.StatusCallback, {CallSid: 'CA2', CallStatus: 'no-answer'}, opts)
  const userCalls = calls.filter(c => c.form.To === ME)
  assert.equal(userCalls.length, 3)
  assert.match(calls.at(-1).form.Twiml, /could not reach Sam/)
})
