# E2 EBT ChatGPT app

A stateless [MCP](https://modelcontextprotocol.io) server that ChatGPT can install as an app, so people never need the GitHub link. It answers only from the public data in this repository (needs map, process models, paperwork catalog and form fillers). It has no accounts, database or logs, and it refuses input that looks like personal information. See [PRIVACY.md](../PRIVACY.md) and [TERMS.md](../TERMS.md).

| Tool | What it does |
| --- | --- |
| `find_help` | Matches a need in plain words to New York needs and processes, plus one related need to offer next |
| `related_needs` | Related needs to offer, best first, each with a reason |
| `search_processes` | Searches the process models |
| `get_process` | Shows a process step by step: who does each step, deadlines, documents and forms |
| `list_paperwork` | Lists the forms and documents for a need or process, with official links |
| `get_form` | Shows one form's details and, when a filler exists, the boxes an applicant fills (labels only) |

All tools are read-only (`readOnlyHint`). Signing in, signatures and submitting always stay with the person.

## Run and test

```sh
cd chatgpt-app
npm install
npm test
npm start            # http://localhost:8787/mcp
```

It needs the rest of the repository next to it (it reads `../needs`, `../processes`, `../paperwork` and `../library`). You can also set `E2EBT_ROOT`.

## Put it online

Any host that runs Node 22 and gives a public HTTPS URL works, such as Render, Fly.io, Railway or Google Cloud Run. Deploy the whole repository, then use `cd chatgpt-app && npm install && npm start` as the start command, with the port in `PORT`. The endpoint is `https://YOUR-HOST/mcp`.

To try it before publishing, turn on developer mode in ChatGPT (Settings, Apps, Advanced) and add the URL as a connector.

## Submit to the ChatGPT app directory

Needs the maintainer's OpenAI account, so nothing here is submitted automatically.

1. Verify the individual or organization in the OpenAI Platform dashboard.
2. Deploy the server, and set `OPENAI_APPS_CHALLENGE` to the domain-verification token. The server returns it at `/.well-known/openai-apps-challenge`.
3. Fill in the listing from [listing.json](listing.json): name, descriptions, URLs (privacy policy, terms, support), the 5 positive and 3 negative test prompts, a logo, and a short video walkthrough. Auth is `none`.
4. Submit, then answer the review.

OpenAI's rules don't allow apps to collect health information, government ID numbers or credentials, which is why this server only serves public knowledge.
