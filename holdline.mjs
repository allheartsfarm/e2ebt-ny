#!/usr/bin/env node
// Hold line CLI. See HOLDLINE.md.
//   node holdline.mjs plan  --agency NUMBER --me NUMBER [--name N] [--label L] [--digits D] [--max-minutes M]
//   node holdline.mjs call  (same flags)      places a real call: only when the person asked for it
//   node holdline.mjs cancel CALL_ID
//   node holdline.mjs serve [--port 8787]     webhook server for Twilio
import {createServer} from 'node:http'
import {plan, startHold, cancelHold, handle, config} from './src/holdline.mjs'

const [cmd, ...rest] = process.argv.slice(2)
const flags = {}
const args = []
for (let i = 0; i < rest.length; i++) {
  if (rest[i].startsWith('--')) flags[rest[i].slice(2)] = rest[i + 1]?.startsWith('--') ? true : rest[++i]
  else args.push(rest[i])
}
const opts = {agency: flags.agency, me: flags.me, name: flags.name, label: flags.label, digits: flags.digits,
  maxMinutes: flags['max-minutes']}
const mask = n => n.slice(0, -4).replace(/\d/g, '•') + n.slice(-4)

try {
  if (cmd === 'plan') {
    const p = plan(opts)
    console.log(JSON.stringify({agency: p.job.a, me: mask(p.job.m), name: p.job.n, label: p.job.l, digits: p.digits,
      maxMinutes: p.timeLimit / 60, dialed: false}, null, 2))
  } else if (cmd === 'call') {
    const r = await startHold(process.env, opts)
    console.log(JSON.stringify({...r, note: 'Holding. Cancel with: node holdline.mjs cancel ' + r.callSid}, null, 2))
  } else if (cmd === 'cancel') {
    const r = await cancelHold(process.env, args[0])
    console.log(JSON.stringify({callSid: r.sid, status: r.status}, null, 2))
  } else if (cmd === 'serve') {
    config(process.env)
    const port = Number(flags.port || process.env.PORT || 8787)
    createServer(async (req, res) => {
      const chunks = []
      for await (const c of req) chunks.push(c)
      const request = new Request(`http://localhost${req.url}`, {method: req.method,
        headers: Object.entries(req.headers).filter(([, v]) => typeof v === 'string'),
        body: req.method === 'POST' ? Buffer.concat(chunks) : undefined})
      try {
        const out = await handle(request, process.env, {log: e => console.log(new Date().toISOString(), JSON.stringify(e))})
        res.writeHead(out.status, Object.fromEntries(out.headers))
        res.end(await out.text())
      } catch (e) {
        console.error(e.message)
        res.writeHead(500).end()
      }
    }).listen(port, () => console.log(`Hold line webhooks on :${port}/hold/ (public URL ${process.env.HOLDLINE_PUBLIC_URL})`))
  } else {
    console.log('Usage: node holdline.mjs plan|call|cancel|serve  (see HOLDLINE.md)')
    process.exitCode = cmd ? 1 : 0
  }
} catch (e) {
  console.error(e.message)
  process.exitCode = 1
}
