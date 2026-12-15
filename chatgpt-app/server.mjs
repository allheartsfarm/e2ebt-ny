// E2 EBT ChatGPT app: a stateless MCP server (Streamable HTTP) with read-only tools over the
// toolkit's public data. It never asks for, stores or logs personal information.
//
//   npm install && npm start          # http://localhost:8787/mcp
//   PORT=8080 npm start
import {createServer} from 'node:http'
import {McpServer} from '@modelcontextprotocol/sdk/server/mcp.js'
import {StreamableHTTPServerTransport} from '@modelcontextprotocol/sdk/server/streamableHttp.js'
import {z} from 'zod'
import {guard, findNeeds, related, searchProcesses, getProcess, paperwork, getForm, graph} from './src/data.mjs'

const NOTE = 'Never include names, phone numbers, emails, SSNs, case numbers or other personal details in tool input.'
const RULES = `E2 EBT helps people in New York (NYC first) get public benefits and services.
Ask one question at a time in plain words. Handle the person's own request first, then offer at most one related need as a yes-or-no question.
Never ask for passwords, phone codes or Social Security numbers in chat. Signing in happens on the agency's own page.
The person signs, attests and presses Submit. Never claim something was filed, approved or scheduled without seeing confirmation.
Not legal advice. Not affiliated with any agency. Check current official instructions for eligibility and deadlines.`

const readOnly = {readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false}
const reply = data => ({content: [{type: 'text', text: JSON.stringify(data, null, 1)}], structuredContent: {result: data}})
const safe = fn => async args => {
  try { return reply(await fn(args)) } catch (e) { return {isError: true, content: [{type: 'text', text: e.message}]} }
}

export function buildServer() {
  const server = new McpServer({name: 'e2ebt', version: '1.0.0'}, {instructions: RULES})

  server.registerTool('find_help', {
    title: 'Find help for a need',
    description: `Match what the person says they need (in general words, e.g. "food stamps", "a place to sleep tonight", "my cash case closed") to New York needs and the processes that meet them. Also returns the best related need to offer next. ${NOTE}`,
    inputSchema: {request: z.string().min(2).max(300).describe('What the person needs, in general words')},
    annotations: readOnly,
  }, safe(({request}) => {
    guard(request)
    const needs = findNeeds(request).slice(0, 3)
    return {
      needs: needs.map(n => ({id: n.id, name: n.name, processes: n.processes})),
      offerNext: needs.length ? related([needs[0].id], {limit: 1}) : [],
      tip: needs.length ? 'Open a process with get_process. Offer offerNext only after the main request is handled.' :
        'No match. Try search_processes, or ask what the person needs most right now.',
    }
  }))

  server.registerTool('related_needs', {
    title: 'Related needs to offer',
    description: `What else someone with these needs probably needs, best first, each with a reason. Offer only the top one. Need ids: ${graph.needs.map(n => n.id).join(', ')}. Situations: ${Object.keys(graph.situations).join(', ')}.`,
    inputSchema: {
      needs: z.array(z.string()).min(1).describe('Need ids the person asked about'),
      have: z.array(z.string()).optional().describe('Need ids already handled'),
      yes: z.array(z.string()).optional().describe('Situations that apply'),
      no: z.array(z.string()).optional().describe('Situations that do not apply'),
    },
    annotations: readOnly,
  }, safe(({needs, have, yes, no}) => related(needs, {have, yes, no})))

  server.registerTool('search_processes', {
    title: 'Search processes',
    description: `Search the New York process models (HRA Cash Assistance, SNAP, fair hearings, Medicaid, shelter, CityFHEPS, supportive housing, SSA disability, IDs, transit and more). ${NOTE}`,
    inputSchema: {query: z.string().min(2).max(200)},
    annotations: readOnly,
  }, safe(({query}) => { guard(query); return searchProcesses(query) }))

  server.registerTool('get_process', {
    title: 'Show a process step by step',
    description: 'Steps of one process with who does each (Applicant, Helper, Advocate or case manager, agency), deadlines, documents, forms and tips. Do the Helper steps for the person; keep the Applicant steps to what only they can do.',
    inputSchema: {id: z.string(), role: z.string().optional().describe('Only steps for this role, e.g. "Applicant"')},
    annotations: readOnly,
  }, safe(({id, role}) => getProcess(id, role)))

  server.registerTool('list_paperwork', {
    title: 'Forms and documents for a need or process',
    description: 'New York forms, notices and supporting documents a need or process asks for: who fills each, official link and whether a filler exists.',
    inputSchema: {need: z.string().optional(), process: z.string().optional()},
    annotations: readOnly,
  }, safe(({need, process}) => {
    if (!need && !process) throw Error('Give a need or a process id')
    return paperwork({need, process})
  }))

  server.registerTool('get_form', {
    title: 'Form details and boxes',
    description: 'Official link and details for one form, plus the boxes an applicant fills (labels only) when a filler exists. Use it to help the person fill the form themselves; never put their answers into tool input.',
    inputSchema: {id: z.string().describe('Catalog id, form number (e.g. "DHS-119") or filler id')},
    annotations: readOnly,
  }, safe(({id}) => getForm(id)))

  return server
}

export function handler() {
  return async (req, res) => {
    const url = new URL(req.url, 'http://local')
    if (url.pathname === '/' || url.pathname === '/health') {
      res.writeHead(200, {'content-type': 'text/plain'}).end('E2 EBT MCP server. Endpoint: /mcp\n')
      return
    }
    if (url.pathname === '/.well-known/openai-apps-challenge' && process.env.OPENAI_APPS_CHALLENGE) {
      res.writeHead(200, {'content-type': 'text/plain'}).end(process.env.OPENAI_APPS_CHALLENGE)
      return
    }
    if (url.pathname !== '/mcp') { res.writeHead(404).end(); return }
    if (req.method !== 'POST') {
      res.writeHead(405, {allow: 'POST'}).end(JSON.stringify({jsonrpc: '2.0', error: {code: -32000, message: 'Method not allowed'}, id: null}))
      return
    }
    // Stateless: a new server and transport per request, nothing kept between requests.
    const server = buildServer()
    const transport = new StreamableHTTPServerTransport({sessionIdGenerator: undefined, enableJsonResponse: true})
    res.on('close', () => { transport.close(); server.close() })
    let body = ''
    for await (const chunk of req) { body += chunk; if (body.length > 64_000) { res.writeHead(413).end(); return } }
    await server.connect(transport)
    await transport.handleRequest(req, res, body ? JSON.parse(body) : undefined)
  }
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const port = Number(process.env.PORT || 8787)
  createServer(handler()).listen(port, () => console.log(`E2 EBT MCP server on http://localhost:${port}/mcp`))
}
