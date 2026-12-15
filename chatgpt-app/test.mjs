import test from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {Client} from '@modelcontextprotocol/sdk/client/index.js'
import {StreamableHTTPClientTransport} from '@modelcontextprotocol/sdk/client/streamableHttp.js'
import {handler} from './server.mjs'
import {findNeeds, related, getForm, getProcess, paperwork, guard} from './src/data.mjs'

test('lookups match the Python tools', () => {
  assert.equal(findNeeds('I need food stamps')[0].id, 'food')
  const r = related(['shelter'], {have: ['cash']})
  assert.ok(r.length && r.every(x => x.need !== 'cash' && x.because.length))
  assert.ok(getProcess('fair-hearing').steps.length > 3)
  assert.ok(getProcess('fair-hearing', 'Applicant').steps.every(s => s.who === 'Applicant'))
  assert.ok(paperwork({need: 'cash'}).some(e => e.id === 'ldss-2921'))
  const f = getForm('DHS-119')
  assert.ok(f.boxes.length && f.urls.length && /never filled/.test(f.leftForPeople))
})

test('personal details are refused', () => {
  for (const bad of ['my ssn is 123-45-6789', 'email me at someone@example.org', 'call 917 555 0100', 'CIN AB12345C'])
    assert.throws(() => guard(bad), /personal information/)
  assert.doesNotThrow(() => guard('I got a notice about my cash case closing'))
})

test('serves read-only tools over Streamable HTTP', async () => {
  const http = createServer(handler()).listen(0)
  const port = http.address().port
  const client = new Client({name: 'test', version: '1'})
  await client.connect(new StreamableHTTPClientTransport(new URL(`http://localhost:${port}/mcp`)))
  const {tools} = await client.listTools()
  assert.deepEqual(tools.map(t => t.name).sort(),
    ['find_help', 'get_form', 'get_process', 'list_paperwork', 'related_needs', 'search_processes'])
  assert.ok(tools.every(t => t.annotations.readOnlyHint === true))
  const found = await client.callTool({name: 'find_help', arguments: {request: 'somewhere to sleep tonight'}})
  assert.ok(!found.isError && found.structuredContent.result.needs.length)
  const refused = await client.callTool({name: 'find_help', arguments: {request: 'my SSN is 123-45-6789'}})
  assert.equal(refused.isError, true)
  await client.close()
  http.close()
})
