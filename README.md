# E2 EBT

E2 EBT is a free toolkit that helps people in New York get public benefits and services: Cash Assistance and SNAP through ACCESS HRA, Medicaid, shelter and housing, disability benefits, care management and the paperwork that comes with them. It is built to be used through an AI assistant such as ChatGPT, so that the person asking for help never has to install anything or read code.

It does three things:

- **Explains the process.** 49 multi-role models of New York assistance processes show who does each step (applicant, helper, advocate, agency) and what comes next. A needs map links related needs, so someone asking about shelter is also offered help with the things that usually come with it.
- **Finds the paperwork.** A catalog of about 290 New York forms, notices and supporting documents says who fills each one and which process uses it.
- **Fills forms safely.** Reusable fillers put confirmed answers into the right boxes of a form, leave signatures, attestations and other people's sections alone, and never submit anything.

> **Not legal advice. Not affiliated with NYC, New York State, SSA or any organization named here.** Rules, forms and deadlines change. Always check the current official instructions, and let the applicant review every answer before they sign.

## Start here (no coding, no GitHub account)

You don't need to install anything, write code or have a GitHub account. You need a ChatGPT account (website or phone app). If this feels like a lot, ask a caseworker, librarian or friend to sit with you. New York public libraries have free computers.

1. Open [ChatGPT](https://chatgpt.com) and start a new chat.
2. Copy this message, change the part in brackets, and send it:

   > Please read the E2 EBT guide at https://raw.githubusercontent.com/allheartsfarm/e2ebt-ny/main/AGENTS.md and follow it. The full toolkit is at https://github.com/allheartsfarm/e2ebt-ny. I live in New York. I need help with [food stamps / cash assistance / a shelter / Medicaid / a letter or form I got]. Ask me one question at a time, use plain words, and never ask for my passwords, codes or Social Security number in this chat.

3. Answer its questions one at a time. You can say "skip" or "I don't know" to any of them.
4. If a website needs you to sign in (ACCESS HRA, my Social Security, MyChart), ChatGPT should hand the screen to you so that you type it yourself. Never type a password or code into the chat.
5. Before anything is sent, read every answer. You (or your case manager) sign, and you press Submit. ChatGPT never signs or submits for you.

**What works on which ChatGPT plan.** Any plan that can browse the web can read this guide, explain each process, list the forms you need and tell you the next step. Filling a PDF form needs a plan that lets you upload files. Signing in to websites and filling online forms needs a plan with ChatGPT's agent (browser) mode. A ChatGPT app and a custom GPT are being prepared so you won't need to paste anything (see [chatgpt-app/](chatgpt-app/README.md)). Privacy: [PRIVACY.md](PRIVACY.md). Terms: [TERMS.md](TERMS.md).

**Need help getting started?** Email the maintainer at rbross3@gmail.com. Please don't send passwords, Social Security numbers, case numbers or copies of your documents by email.

## Privacy

This repository holds reusable tools only. It contains no applicant's name, identifiers, filled forms, messages, credentials or keys, and it must stay that way.

- Answers and drafts live in a private folder outside the repository (`CASE_HOME`, default `~/.e2ebt-documents`). `.gitignore` blocks PDFs, images and private folders.
- Passwords, phone codes and SSNs are never collected in chat. Sign-in happens on the agency's own page through the browser's secure handoff.
- `python3 privacy_check.py` (part of `npm test`) fails on personal email addresses, SSN-shaped numbers, keys and attachments. Maintainers can list their own details, one per line, in an untracked `.privacy-denylist` file so the check blocks them too.
- Treat every person as a fresh applicant: one private chat and one browser session each.

## Third-party forms

No form PDFs are stored here. Fillers record box names and short labels plus a link to the official source, and the blank is downloaded from the agency (or requested from the organization) when it is needed. Federal forms such as SSA's are U.S. government works and are in the public domain. Blank forms that only collect information are generally not protected by copyright in the U.S. (37 CFR 202.1(c)), but instructions, consent text and organization branding can be, so don't commit blanks from New York agencies or private organizations. Link to them instead. Organizations named in a filler (for example a clubhouse or Health Home) have not reviewed or endorsed this project.

## License

[Apache License 2.0](LICENSE). Contributions are accepted under the same license. Never include real applicant data in an issue, pull request or test.

## How it is organized

End-to-end testing for the path to EBT. A ChatGPT-assisted toolkit for NYC benefits, with a blank profile for every applicant. Independent software, unaffiliated with NYC. No unattended filings.

## Start in ChatGPT with the code connected (developers)

Connect this repository, open a private conversation and ask “Use E2 EBT and read AGENTS.md. Help me with SNAP. Check for an existing application first and ask one question at a time.” Substitute a program or need. The assistant should check current access and follow the visible application. An unsupported browser or app-only step becomes a guided handoff. No account or service credentials are included.

## Package and test

Node 22.12+, Python 3.11+, Tesseract with English data for scanned forms. No Node packages are required.

```sh
python3 -m pip install -r requirements.txt
npm test
node run.mjs find "storage"
node run.mjs route bundle snap medicaid
node run.mjs route city-initial cityfheps
```

The build generates a searchable HRA-guide.html and HRA-workflows.zip with an index and 160 BPMN diagrams. The diagrams are explanatory. The executable logic lives in services.mjs, case.mjs, draft.mjs and assist.mjs. Reference paths can change. Run a fresh account check at each visit. The existing hra-applicant.mjs helper is a memory-only intake example. Its next steps are preliminary. Use nextStep and planPage for draft permissions.

## Scope and verification

| Route type | Count | Capability |
| --- | ---: | --- |
| Application | 10 | Prepare a new or resumed filing, including a separate child support app handoff |
| Grant | 8 | Check the active cash case and pending emergency requests |
| Renewal | 7 | Check current action window and notice |
| Change | 7 | Check change type, person, dates and available channel |
| Referral | 48 | Follow source and log referral progress |
| View | 51 | Review status, proofs, notices, account or help |
| Private | 29 | Applicant action |

The catalog references the [NYC manual](https://www.nyc.gov/assets/hra/ACCESSHRA/pdf/announcements/welcome_english.pdf). Channel checks on 2026-12-14 used the [agency FAQ](https://www.nyc.gov/site/hra/help/access-hra-frequently-asked-questions.page), [mobile instructions](https://www.nyc.gov/site/hra/help/accesshramobile.page), [SNAP paper alternatives](https://www.nyc.gov/site/hra/help/snap-application-documents.page) and [emergency assistance guide](https://access.nyc.gov/programs/one-shot-deal/). Check actual availability, current notices and household-specific conditions. CityFHEPS initial screening and renewal have different paths. A bundle checks cash, food and health outcomes independently. Review separate emergency needs. Contact the listed provider for provider-only processes.

## Process models

`processes/` holds 49 multi-role BPMN 2.0 models of NYC assistance processes: HRA cash, SNAP, document requests, employment appointments, fair hearings, Medicaid and plan appeals, care management, clubhouses, SPOA, APS, SSA disability, legal intake, shelter, CityFHEPS, supportive housing, lotteries, HEAP, Fair Fares, Access-A-Ride, IDs and more. Each has a pool per organization and a lane per role. See [processes/README.md](processes/README.md) and [processes/CATALOG.md](processes/CATALOG.md).

```sh
python3 processes.py find "food"
python3 processes.py show fair-hearing
```

## Needs map and paperwork catalog (New York)

`needs/graph.json` is a map of 28 needs (shelter, proof of homeless time, supportive housing, rent help, storage, cash, food, work rules, Medicaid, mental health, care management, disability income, accommodations, legal help, IDs, phone, transit and more) and 65 links between them, each with a reason, so that someone asking for one thing is offered the related things they may not know to ask for. `paperwork/catalog.json` lists about 290 New York forms, notices and supporting documents (HRA Cash Assistance and SNAP, ABAWD, emergency grants, Medicaid, supportive housing / 2010e in CAPS, CityFHEPS, Section 8 and NYCHA, DHS shelter, HASA, Health Homes, IDs and transit, SSA disability representation, legal services intake, releases, HUD homelessness documentation), with who fills each, the process that uses it and its filler. Research notes are in `paperwork/research/`.

```sh
python3 needs.py related shelter --have cash
python3 paperwork.py process supportive-housing-2010e
python3 paperwork.py gaps                       # applicant forms with no filler yet
python3 paperwork.py blanks /private/blanks     # on a computer that can reach agency sites: download blanks, draft fillers
```

## Private state

By default use in-memory functions. For local persistence, supply a private E2_HOME directory outside the repository and an E2_KEY secret of at least 24 characters from a local secret manager. Keep the same key for future sessions. Losing the key loses access. The example below uses disposable synthetic state only.

```sh
export E2_HOME="$(mktemp -d)"
export E2_KEY="$(openssl rand -hex 32)"
echo '{"person":"sample","period":"winter","caseKey":"case-a","program":"snap"}' | node run.mjs start demo
node run.mjs ask demo
node run.mjs status demo
echo '{}' | node run.mjs agenda demo
```

The record command accepts JSON on stdin with revision from status and an event. Each event has a unique id, scope copied from status, date (New York YYYY-MM-DD), kind, and ref (opaque source alias). Never put real identifiers in aliases. Duplicate IDs are idempotent only for identical payloads. Use new IDs for corrections. A stale revision stops the write. The case file is encrypted with AES-256-GCM and a fresh scrypt salt per save. Writes lock the alias, verify decryption, rename and verify again. On interrupted writes verify no live writer before inspecting a stale lock. Prevent rollback by retaining your latest revision separately. Backups and existing PDFs are unaffected by withdrawal.

| Event | Additional fields |
| --- | --- |
| answer, skip, withdraw | field returned by ask. For answer include value, boolean for yes or no, and replace true only after confirming a correction |
| proof | member, proof, stage, optional due, expires, pages, expected, signatureRequired, signed |
| notice | category, optional due |
| task | task, status of open, scheduled, done or cancelled, optional due |
| filing | status of attempted, submitted, receipt, pending or verified not-received |
| decision | component, status of approved, denied, partial, withdrawn, pending or closed, optional appealBy and supersedes event ID |
| referral | status of requested, received, scheduled, completed or unavailable |
| pause, resume | No extra fields |

Proof stages include required, collected, reviewed, transmitted, receipt, indexed, accepted, waived, rejected, missing, conflict, unavailable and declined. Match case, member, period and proof. Use separate proof aliases per request. For new versions recheck page count, expiry and signing. Deadlines are calendar differences, never legal calculations. Unknown information remains unresolved.

## Live draft interface

The next and agenda commands take a live observation JSON via stdin. Use scope, checkedOn, authenticated, matched, existing (none, draft, pending or filed), available, resumed, activeCA, overlapChecked, overlap, accessible, errors, loading and finalReview only as observed. A stale date or mismatch blocks edits. The screen command accepts {live,page,bindings}. Do not log the private preview.

The assist(tab, caseRecord, {verify, review, bindings}) export expects a compatible tab with URL and scoped Playwright locators. The host must implement verify(tab) from current observations and review(preview) from the applicant's exact approval. For a fill return {scope,review,action:"fill-selected",indexes} using the current review hash. For reviewed nonfinal navigation only, verify must provide nonFinal and reviewedAll true and the applicant approves {scope,review,action:"next-draft-page",label}. A changed screen ends the batch. Each edit is checked before and after. No credentials, broad selectors, arbitrary URLs or automatic final buttons. Buttons coded as submit stay manual, even when labeled Next.

For unfamiliar labels, inspect the field in context. Bind a single index to {screen,scope,member,date,reviewed:true,field} for an equivalent confirmed field, or supply answer instead of field for one screen only. Do not use bindings for identifiers or another household member. Unsupported controls stay manual. Assertions about verified identity, review, portal state and evidence depend on the host. Synthetic tests do not demonstrate a live filing.

## PDF preparation and notices

Use a separate CASE_HOME folder on encrypted private storage. Files there are plaintext. The default is ~/.e2ebt-documents. Never put original documents or generated drafts in Git. Start with python3 forms.py scan sample, place blank PDFs in the sample/input directory and run python3 forms.py discover sample. Inspect all numbered previews, field owners, versions, existing marks, geometry and errors. Use python3 forms.py approve sample REVIEW_FOLDER FORM_ID only for verified blanks, then python3 forms.py ask sample FORM_ID. Supply {key,value,status:"confirmed",source} on stdin to python3 forms.py answer sample. Build with python3 forms.py build sample FORM_ID. Review the checklist and each page. Signatures and legal declarations stay manual. Keep the bundle private.

Use python3 notice.py PATH on a permitted private copy only. Candidate lines may include personal details. Read the full notice, check all pages and record only minimized references. Verify printed dates and channels before acting. Missing text and missing notices do not establish that nothing is due.
## Handing status to a personal tracker

A personal tracker (for example a private life dashboard) owns wellness, care coordination, task history and document tracking. E2 EBT owns reusable HRA browser automation. `src/handoff.mjs` validates minimized reviewed v1 status/deadline events; see `examples/handoff.synthetic.json`. No case number, address, document contents, login data, raw messages or medical details cross the boundary. The receiving system must reconcile rather than automatically close tasks. Use a user-reviewed local file, not a shared account or database.

The catalog is a starting point, not a guarantee of exhaustive or current portal coverage. No private tracker data is included.

Use reviewedExport from export.mjs only after checking each selected event. It requires a new pseudonym for the exported event and explicit evidence type, omits unselected items and all free text, and runs the existing v1 validator. It never pushes to another repository.

## Review before reuse

Use compare(from, to) in reuse.mjs for proposals and reuse(from, to, selection) only after approval. Include action confirm-transfer, source, target, review and selected fields. The two cases must match on applicant and period. The date and exact facts are part of the approval. Only same-day contact, language, mailing and housing facts are transferable. Update household and financial facts separately.

For standalone Medicaid or MSP verify the observed healthChannel (hra or state) for the applicant. For changes and renewals set windowVerified only if the account or current notice confirms it. Recheck the member on each page. Do not switch the applicant's answers to another household member. Confirm nonFinal and reviewedAll before navigation. Never use a SNAP-only channel for the combined application.

For an existing private tracker, use reconcile(c, tracker, selection, live) from reconcile.mjs in memory. Select exact local case, person, program and period strings plus scope, checkedOn, matched and readApproved for this review. Use the live observations only for this applicant. A missing decision notice stays flagged until reviewedDecisionNotice (zero-based notice index) and confirmedDecision match the observed case status. The result contains local row indexes. Never log them or share the projection. No record is copied into a second tracker.

## Read HRA documents and notices

`node records.mjs PERSON` lists the applicant's own required, suggested and uploaded documents and their E-Notices from ACCESS HRA (read-only, using the saved sign-in from `signin.mjs`) and saves the list in CASE_HOME. `node records.mjs PERSON save N` saves notice N, only after the applicant says yes to it, and reads it with `notice.py`. See "Reading HRA documents and notices" in AGENTS.md.

## Fill any form you are sent

See [FORMS.md](FORMS.md). `autofill.py` keeps one reusable filler per form in `library/`, fills private drafts from confirmed answers, never signs, and drafts a new filler when a new form arrives. `gather.py` proposes answers from known facts, a Chase CSV or saved notices for one-step confirmation.

## Monthly SNAP job search record (FIA-1021x)

Use `python3 job_search.py /private/month.json /private/draft.pdf` after installing
requirements.txt. Keep both paths outside the repository. The script downloads
[HRA's English blank](https://www.nyc.gov/assets/hra/downloads/pdf/FIA-1021x-E.pdf)
without sending applicant data. For offline use add `--blank /private/blank.pdf`.
Only the reviewed June 5, 2026 version is supported. A changed file requires
layout review. Confirm the requested form with HRA or PACE before using this
record for any request labeled FIA-1021b.

Example private input (fictional):

```json
{"name":"Example Person","case_number":"0001","month":"2026-02",
 "activities":[{"date":"2026-02-02","activity":"Applied for a position",
                "employer":"Example Company","minutes":null}]}
```

Enter one row per activity, up to 38. Use the applicant's actual personal
minutes, an explicitly reported estimate such as `[10,25]` (marked Est.), or null.
Do not repeat a daily estimate on each activity. Never derive duration from email timestamps or add automated
processing time. Group related messages only when the time covers the group.
Keep failed deliveries separate. The output is editable, unsigned and never
submitted. Ask about missing times one at a time. Review qualifying activities
with the applicant and provider before the applicant signs and dates page 3.

When only daily estimates are known, add a top-level property such as
`"daily_minutes":{"2026-02-02":[10,30]}` and leave minutes null on that date.
The draft lists the total once and references it on the other rows. The form
asks for individual times, so obtain the breakdown before certifying.
