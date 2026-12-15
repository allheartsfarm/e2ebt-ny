// Hold line: waits on hold for a person, then bridges them in.
//
// It calls an agency line (for example DSS OneNumber), sends any menu digits,
// and listens through hold music. When a person answers, it says it is an
// automated assistant, asks them to hold a few seconds, calls the applicant,
// and joins everyone in one call that ends when either side hangs up.
//
// Runs on Twilio with no packages. The handler takes a web Request and returns
// a Response, so the same code runs under Node (holdline.mjs serve) or as a
// Cloudflare Worker. Call state travels in the signed webhook URLs, so no
// database is needed. Credentials come from the environment, never from Git.

const API = 'https://api.twilio.com/2010-04-01'
const MAX_USER_TRIES = 3
const PROBE_GAP_MS = 120000
const BRIDGE_WAIT_MS = 180000

// Phrases that come from recordings, menus and hold announcements.
const HOLD = [
  'your call is important', 'please stay on the line', 'please hold', 'remain on the line',
  'stay on the line', 'continue to hold', 'estimated wait', 'wait time', 'in the order',
  'next available', 'all of our', 'currently assisting', 'currently helping', 'higher than normal',
  'high call volume', 'thank you for your patience', 'thank you for holding', 'thank you for waiting',
  'monitored or recorded', 'may be recorded', 'recorded for quality', 'visit our website', 'visit us at',
  'press', 'para espanol', 'para español', 'oprima', 'dial', 'menu', 'option', 'extension',
  'hours of operation', 'business hours', 'office is closed', 'call back', 'callback', 'do not hang up',
  'leave a message', 'after the tone', 'mailbox', 'goodbye',
]

// Phrases a person says when they pick up.
const HUMAN = [
  'my name is', 'speaking', 'how can i help', 'how may i help', 'how can i assist', 'how may i assist',
  'what can i do for you', 'who am i speaking', 'who is this', 'can i have your', 'may i have your',
  'can i get your', 'what is your', "what's your", 'are you there', 'can you hear me', 'anyone there',
  'is anybody there', 'is someone there', 'hello hello', 'case number', 'social security number',
  'date of birth', 'spell your', 'first and last name', 'this is', 'good morning', 'good afternoon',
]
const GREETING = new Set(['hello', 'hi', 'hey', 'yes', 'yeah', 'hello?'])
const AGREE = /\b(yes|yeah|yep|sure|ok|okay|go ahead|fine|alright|all right|i can|i will|uh huh|mhm|of course|no problem)\b/

export function normalize(text) {
  return String(text || '').toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g, '')
    .replace(/[^a-z0-9' ]+/g, ' ').replace(/\s+/g, ' ').trim()
}

// A short fingerprint of a transcript, used to spot recordings that repeat.
export function fingerprint(text) {
  return normalize(text).split(' ').slice(0, 6).join(' ')
}

// Decide whether a transcript heard on hold is a recording or a person.
// Returns {kind: 'human' | 'hold' | 'unclear' | 'silence', reason}.
export function classify(text, seen = []) {
  const t = normalize(text)
  if (!t) return {kind: 'silence', reason: 'nothing heard'}
  const f = fingerprint(t)
  if (seen.includes(f)) return {kind: 'hold', reason: 'repeated, so a recording'}
  const hold = HOLD.find(p => t.includes(p))
  if (hold) return {kind: 'hold', reason: `recording phrase "${hold}"`}
  const human = HUMAN.find(p => t.includes(p))
  if (human) return {kind: 'human', reason: `greeting phrase "${human}"`}
  const words = t.split(' ')
  if (words.length <= 3 && words.some(w => GREETING.has(w))) return {kind: 'human', reason: 'short greeting'}
  return {kind: 'unclear', reason: 'no known phrase'}
}

// Is the reply to "can you hold for them?" from a person?
export function confirms(speech, digits, seen = []) {
  if (digits) return true
  const c = classify(speech, seen)
  if (c.kind === 'silence' || c.kind === 'hold') return false
  return c.kind === 'human' || AGREE.test(normalize(speech))
}

const E164 = /^\+[1-9]\d{7,14}$/
export function checkNumber(n, what) {
  const s = String(n || '').replace(/[\s().-]/g, '')
  const v = /^\d{10}$/.test(s) ? '+1' + s : /^1\d{10}$/.test(s) ? '+' + s : s
  if (!E164.test(v)) throw new Error(`${what} must be a phone number like +17185551399`)
  return v
}

export function xml(s) {
  return String(s).replace(/[<>&"']/g, c => ({'<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;', "'": '&apos;'}[c]))
}
const twiml = body => new Response(`<?xml version="1.0" encoding="UTF-8"?><Response>${body}</Response>`,
  {headers: {'content-type': 'text/xml'}})
const say = text => `<Say voice="Polly.Joanna">${xml(text)}</Say>`

function encodeJob(job) {
  return btoa(unescape(encodeURIComponent(JSON.stringify(job)))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
}
function decodeJob(s) {
  const b = s.replace(/-/g, '+').replace(/_/g, '/')
  return JSON.parse(decodeURIComponent(escape(atob(b + '='.repeat((4 - b.length % 4) % 4)))))
}

// Twilio signs each webhook: HMAC-SHA1 of the full URL plus the sorted POST params.
export async function signature(authToken, url, params) {
  const data = url + Object.keys(params).sort().map(k => k + params[k]).join('')
  const enc = new TextEncoder()
  const key = await crypto.subtle.importKey('raw', enc.encode(authToken), {name: 'HMAC', hash: 'SHA-1'}, false, ['sign'])
  const mac = new Uint8Array(await crypto.subtle.sign('HMAC', key, enc.encode(data)))
  return btoa(String.fromCharCode(...mac))
}
function same(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || a.length !== b.length) return false
  let d = 0
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i)
  return d === 0
}

export function config(env) {
  const need = ['TWILIO_ACCOUNT_SID', 'TWILIO_AUTH_TOKEN', 'TWILIO_FROM', 'HOLDLINE_PUBLIC_URL']
  const missing = need.filter(k => !env[k])
  if (missing.length) throw new Error(`Set ${missing.join(', ')} in the environment (never in Git)`)
  return {sid: env.TWILIO_ACCOUNT_SID, token: env.TWILIO_AUTH_TOKEN, from: checkNumber(env.TWILIO_FROM, 'TWILIO_FROM'),
    base: env.HOLDLINE_PUBLIC_URL.replace(/\/+$/, '')}
}

const link = (cfg, path, job) => `${cfg.base}/hold/${path}?j=${encodeJob(job)}`

async function twilio(cfg, path, form, fetchImpl) {
  const res = await fetchImpl(`${API}/Accounts/${cfg.sid}/${path}`, {
    method: 'POST',
    headers: {authorization: 'Basic ' + btoa(`${cfg.sid}:${cfg.token}`), 'content-type': 'application/x-www-form-urlencoded'},
    body: new URLSearchParams(form).toString(),
  })
  const body = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(`Twilio ${res.status}: ${body.message || 'request failed'}`)
  return body
}

// Build the job for one hold call. Nothing is dialed here.
export function plan({agency, me, name = 'the caller', label = 'the agency', digits = '', maxMinutes = 180}) {
  const job = {a: checkNumber(agency, 'agency'), m: checkNumber(me, 'your number'), n: String(name).slice(0, 40),
    l: String(label).slice(0, 40), s: [], p: 0, t: 0}
  if (digits && !/^[0-9wW*#]+$/.test(digits)) throw new Error('digits may hold only 0-9, *, # and w (half-second pause)')
  if (job.a === job.m) throw new Error('The agency number and your number are the same')
  const minutes = Math.min(Math.max(Number(maxMinutes) || 180, 5), 240)
  return {job, digits, timeLimit: minutes * 60}
}

// Place the agency call. Only run this when the person asked for this exact call.
export async function startHold(env, opts, fetchImpl = fetch) {
  const cfg = config(env)
  const {job, digits, timeLimit} = plan(opts)
  const form = {To: job.a, From: cfg.from, Url: link(cfg, 'agency/listen', job), Method: 'POST', TimeLimit: String(timeLimit)}
  if (digits) form.SendDigits = digits
  const call = await twilio(cfg, 'Calls.json', form, fetchImpl)
  return {callSid: call.sid, status: call.status}
}

export async function cancelHold(env, callSid, fetchImpl = fetch) {
  const cfg = config(env)
  if (!/^CA[0-9a-f]{32}$/.test(callSid)) throw new Error('Give the call id that starts with CA')
  return twilio(cfg, `Calls/${callSid}.json`, {Status: 'completed'}, fetchImpl)
}

function listen(cfg, job) {
  return twiml(`<Gather input="speech" timeout="30" speechTimeout="auto" actionOnEmptyResult="true" ` +
    `speechModel="phone_call" action="${xml(link(cfg, 'agency/heard', job))}" method="POST"></Gather>` +
    `<Redirect method="POST">${xml(link(cfg, 'agency/listen', job))}</Redirect>`)
}

function probe(cfg, job) {
  return twiml(`<Gather input="speech dtmf" numDigits="1" timeout="6" speechTimeout="auto" actionOnEmptyResult="true" ` +
    `action="${xml(link(cfg, 'agency/confirm', job))}" method="POST">` +
    say(`Hi, this is an automated assistant holding the line for ${job.n}. ` +
      `I can connect ${job.n} in about ten seconds. Can you hold for them? Please say yes.`) +
    `</Gather><Redirect method="POST">${xml(link(cfg, 'agency/confirm', job))}</Redirect>`)
}

const remember = (job, text) => {
  const f = fingerprint(text)
  if (f && !job.s.includes(f)) job.s = [...job.s, f].slice(-8)
}

async function callUser(cfg, job, fetchImpl) {
  const next = {...job, t: job.t + 1, u: 0}
  await twilio(cfg, 'Calls.json', {To: job.m, From: cfg.from, Url: link(cfg, 'me/answer', next), Method: 'POST',
    Timeout: '30', StatusCallback: link(cfg, 'me/status', next), StatusCallbackMethod: 'POST',
    StatusCallbackEvent: 'completed'}, fetchImpl)
}

async function giveUp(cfg, job, fetchImpl) {
  if (!job.c) return
  await twilio(cfg, `Calls/${job.c}.json`, {Twiml: `<Response>${say(`Sorry, I could not reach ${job.n}. ` +
    `They will call back. Thank you, goodbye.`)}<Hangup/></Response>`}, fetchImpl).catch(() => {})
}

function conference(job, lead) {
  const opts = lead
    ? `startConferenceOnEnter="true" endConferenceOnExit="true" beep="false"`
    : `startConferenceOnEnter="false" endConferenceOnExit="true" beep="false" waitUrl="WAIT" waitMethod="POST"`
  return `<Dial><Conference ${opts}>${xml(job.r)}</Conference></Dial><Hangup/>`
}

// Webhook entry point. Mount at /hold/*.
export async function handle(request, env, {fetchImpl = fetch, log = () => {}, now = Date.now} = {}) {
  const cfg = config(env)
  const url = new URL(request.url)
  const path = url.pathname.replace(/^.*\/hold\//, '')
  if (request.method !== 'POST') return new Response('Not found', {status: 404})
  const params = Object.fromEntries(new URLSearchParams(await request.text()))
  const publicUrl = cfg.base + url.pathname.replace(/^.*(\/hold\/)/, '$1') + url.search
  const sent = request.headers.get('x-twilio-signature')
  if (!same(sent, await signature(cfg.token, publicUrl, params))) return new Response('Bad signature', {status: 403})
  let job
  try { job = decodeJob(url.searchParams.get('j') || '') } catch { return new Response('Bad job', {status: 400}) }

  switch (path) {
    case 'agency/listen':
      return listen(cfg, job)

    case 'agency/heard': {
      const heard = params.SpeechResult || ''
      const c = classify(heard, job.s)
      log({step: 'heard', kind: c.kind, reason: c.reason})
      if (c.kind === 'human') return probe(cfg, job)
      if (c.kind === 'unclear' && normalize(heard).split(' ').length >= 4 && now() - job.p > PROBE_GAP_MS) {
        remember(job, heard)
        return probe(cfg, {...job, p: now()})
      }
      if (c.kind !== 'silence') remember(job, heard)
      return listen(cfg, job)
    }

    case 'agency/confirm': {
      if (!confirms(params.SpeechResult, params.Digits, job.s)) {
        log({step: 'confirm', ok: false})
        if (params.SpeechResult) remember(job, params.SpeechResult)
        return listen(cfg, job)
      }
      const ready = {...job, c: params.CallSid, r: 'hold-' + (params.CallSid || '').slice(-12), w: now()}
      log({step: 'confirm', ok: true})
      await callUser(cfg, ready, fetchImpl)
      return twiml(say(`Thank you. Calling ${job.n} now. This takes about ten seconds.`) +
        conference(ready, false).replace('WAIT', xml(link(cfg, 'agency/wait', ready))))
    }

    case 'agency/wait':
      if (job.w && now() - job.w > BRIDGE_WAIT_MS) {
        log({step: 'wait', gaveUp: true})
        await giveUp(cfg, job, fetchImpl)
        return twiml('<Pause length="2"/>')
      }
      return twiml(say(`Still connecting ${job.n}. Thank you for waiting.`) + '<Pause length="8"/>')

    case 'me/answer':
      return twiml(`<Gather input="dtmf speech" numDigits="1" timeout="8" speechTimeout="auto" actionOnEmptyResult="true" ` +
        `action="${xml(link(cfg, 'me/join', job))}" method="POST">` +
        say(`A person from ${job.l} picked up and is waiting for you. Press 1 or say yes to join now.`) +
        `</Gather><Redirect method="POST">${xml(link(cfg, 'me/join', job))}</Redirect>`)

    case 'me/join': {
      const yes = params.Digits === '1' || AGREE.test(normalize(params.SpeechResult))
      if (yes) {
        log({step: 'join', ok: true})
        return twiml(say(`Connecting you to ${job.l}.`) + conference(job, true))
      }
      if ((job.u || 0) < 1) {
        const again = {...job, u: (job.u || 0) + 1}
        return twiml(`<Redirect method="POST">${xml(link(cfg, 'me/answer', again))}</Redirect>`)
      }
      log({step: 'join', ok: false})
      if (job.t < MAX_USER_TRIES) await callUser(cfg, job, fetchImpl)
      else await giveUp(cfg, job, fetchImpl)
      return twiml(say('Okay. I will call you right back.') + '<Hangup/>')
    }

    case 'me/status': {
      const status = params.CallStatus
      log({step: 'me-status', status, try: job.t})
      if (['busy', 'no-answer', 'failed', 'canceled'].includes(status)) {
        if (job.t < MAX_USER_TRIES) await callUser(cfg, job, fetchImpl)
        else await giveUp(cfg, job, fetchImpl)
      }
      return new Response(null, {status: 204})
    }
  }
  return new Response('Not found', {status: 404})
}

export default {fetch: (request, env) => handle(request, env)}
