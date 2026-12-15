# Assistance processes as multi-role BPMN

Every process someone in New York might go through to get public, nonprofit, medical or HRA help is modeled here once, generically, so the next person can reuse it.

- `specs/ID.json` is the source for each process. Edit these.
- `bpmn/ID.bpmn` is generated BPMN 2.0 with diagram layout. Open it in [bpmn.io](https://demo.bpmn.io/) or Camunda Modeler.
- `index.json` and `CATALOG.md` are the generated catalog.

```sh
python3 processes.py build                       # after editing a spec
python3 processes.py find "snap denied"
python3 processes.py show snap-application        # every role's steps, documents, deadlines, sources
python3 processes.py show snap-application --role helper
```

## How a model is laid out

- **One pool per organization.** The applicant side is one pool. Each agency, clinic, plan or nonprofit is its own pool.
- **One lane per role.** On the applicant side: *Applicant*, *Helper (AI assistant or trusted person)* and *Advocate or case manager*. Organizations have lanes such as intake, worker or hearing unit.
- **Message flows** connect pools: an application sent, a notice mailed, a reply. Sequence flows stay inside a pool.
- **Deadlines** are timer boundary events (for example the due date on an HRA W-113K). Waits for a reply that may not come use an event-based gateway with a timer.
- **Shared processes** are call activities. "Answer the documentation request" in Cash Assistance calls `hra-document-request`; denials call `fair-hearing`.

Steps link to the rest of the toolkit instead of repeating it:

| Step field | Points to |
| --- | --- |
| `form` | a filler in `library/` (see FORMS.md) |
| `portal` | a saved sign-in in `portals.json` (`accesshra`, `mychart`, `my-ssa`) |
| `route` | an ACCESS HRA route (`node run.mjs route ID`) |
| `process` | another process here |

`basis` says where a model came from: `case-observed` processes were modeled from a real case with every personal detail removed; `public-guidance` ones come from official program pages. Neither is legal advice, and agencies change their steps. Always read the current notice and official page.

## Spec format

```json
{
 "id": "fair-hearing", "title": "...", "category": "legal", "basis": "public-guidance",
 "summary": "...", "who": "...", "agencies": [], "documents": [], "deadlines": [], "tips": [], "related": [],
 "pools": [{"id": "side", "name": "Applicant side"}, {"id": "otda", "name": "NYS OTDA"}],
 "roles": [{"id": "helper", "name": "Helper", "pool": "side"}, {"id": "oah", "name": "Hearings office", "pool": "otda"}],
 "sources": [{"title": "...", "url": "https://..."}],
 "steps": [
  {"id": "req", "role": "advocate", "type": "send", "name": "Request a hearing", "to": ["o_st", "wait"], "route": "hearing"},
  {"id": "ok", "role": "helper", "type": "xor", "name": "Won?", "to": ["comply|Yes", "more|No"]}
 ]
}
```

Step types: `start`, `start:message`, `start:timer`, `task`, `manual`, `send`, `receive`, `service`, `call` (with `process`), `xor`, `and`, `event`, `wait` (with an ISO 8601 `timer` like `P3D`), `catch`, `throw`, `end`, `end:message`. A `to` entry is `stepId` or `stepId|branch label`; a step in another pool becomes a message flow. A task can carry `deadline: {"after": "P10D", "to": "stepId", "name": "..."}`.

`python3 processes.py build` refuses a spec with a dangling step, a step no start reaches or that never finishes, an unlabeled branch, an unknown form, portal, route or process, or anything that looks like an email address or SSN. Specs never hold names, contact details or case data of any person.

## Using it from ChatGPT

If code can run, use `find` and `show`. If not, read `processes/CATALOG.md`, then `processes/specs/ID.json`. Walk the applicant through the *Helper* and *Advocate* lanes for them; the applicant's own lane is only the steps only they can do (approve, sign, attend). Ask one question at a time.
