# New applicant workflow

Use Node 22.12+ in this folder. Run node test-fresh.mjs. No credentials, network access, database or applicant records are required for the tests.

For each person, use a separate private browser session and a new applicant() instance from hra-applicant.mjs. Never reuse another person's signed-in browser. Verify authorization and the applicant before binding a live tab. The binding compares the supplied tab object and relies on the operator to verify the account. Stop and clear on account changes, logout or loss of access. Never import private owner files, prior chats, contact lists or documents.

1. For registration hand control to the applicant. Use secure sign-in. A new login alone does not rule out prior benefits. Check the programs and lookback period displayed. The applicant handles identity matching.
2. Inspect applications, cases, drafts, notices and action windows. Keep unknown status unknown. Route pending requests to follow-up. A new user cannot assume access to an active-case action.
3. Read the current page via inspect from hra-screen.mjs on a supported browser tab. Call step using reviewed state. Use ask-inline.form for inline questions. Normalize confirmed Yes and No to booleans. Never infer an answer from the first choice. Keep sensitive identifiers private. Review a new field's meaning and choices before learn and answer. Never guess omitted household members or assume their answers match.
4. Treat suggestions as drafts. Confirm each current fact. Use the supervised draft adapter described in README.md for reviewed draft controls. Use the site's own navigation and recheck the page. Leave authorization, signature and filing to the applicant.
5. Retain receipt and deadlines privately. The in-memory profile does not persist after clear or process exit. Use portal Save and Exit when offered. Verify the draft before closing. A referral, worker-only step or unavailable filing requires the relevant service channel.

Example for a browser-enabled thread after confirming an existing account and a new application is available

    import {applicant} from './hra-applicant.mjs'
    const person = applicant()
    person.bind(tab, true)
    person.setup(tab, {account:true, loggedIn:true, linked:false, prior:false})
    const state = {authenticated:true, existing:'none', available:true, visible:['housing']}
    const result = person.step(tab, 'cash', state, '2026-12-13')
    console.log(result.form)
    person.clear()

Replace all example flags, field keys and date with facts from the live session. This example only constructs a question. It cannot sign in or file a claim.
