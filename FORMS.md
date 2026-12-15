# Form fillers

Every PDF form an applicant is sent by an agency or organization gets one saved
filler in `library/`. A filler is a small JSON map from the form's own boxes to
the shared answer keys in `keys.json`. Answer a key once and it fills every form
that asks for it. Anyone who receives the same form can reuse its filler with
their own answers. Fillers contain no personal data.

## Fill a form

```sh
python3 autofill.py list
python3 autofill.py ask nys-clubhouse-application-2025 PERSON     # next missing answer
python3 autofill.py fill nys-clubhouse-application-2025 PERSON --blank /private/blank.pdf
```

The draft PDF and a checklist (`.md`) are written to the private case folder
(`CASE_HOME/PERSON`, default `~/.e2ebt-documents`). The checklist lists what was
filled, what is still needed, what was held back and what the applicant or the
organization must complete. Drafts stay editable and unsigned.

Safety rules the engine enforces:

- Signatures, initials, dates signed, attestations, consents and provider, referrer, agency or representative sections are never filled.
- SSN, Medicaid CIN, Medicare number and HRA case number are written only with `--allow ssn,cin,...` and are masked in every checklist and log.
- A box that already holds an answer is never overwritten.
- A filler only fills the exact blank it was built from (SHA-256). Public forms whose editions change (SSA-827, SSA-1696, SSA-3373) are matched by label with `--new-edition-ok`, and the checklist says to check every box.
- Nothing is sent, uploaded or submitted.

### SSN and other sensitive numbers

Sensitive numbers are not kept with the other answers unless the applicant chooses to. To type one only at the moment of filling:

```sh
python3 autofill.py fill ssa-827 PERSON --blank /private/ssa-827.pdf --new-edition-ok --ask ssn
```

The prompt hides what is typed. The number is used for that one form, never saved, never printed, and masked in the checklist. In ChatGPT there is no hidden prompt, so never ask for an SSN in chat: leave the box blank for the applicant or their case manager to write in.

## Where answers come from

Answers live in the private case folder used by `forms.py`. Only confirmed answers fill forms.
`gather.py` proposes answers with a source for each:

```sh
python3 gather.py facts PERSON /private/facts.json   # from memory, chats or the applicant's own sent mail
python3 gather.py chase PERSON /private/chase.csv    # income sources from a Chase activity CSV
python3 gather.py mail PERSON /private/messages/     # CIN or case numbers in saved notices
python3 gather.py pending PERSON                     # what is waiting for a yes
python3 gather.py confirm PERSON phone email dob     # accept as shown
```

An assistant with email or memory access writes `facts.json`, then shows the
applicant the `pending` list once so they can confirm everything in one step.

## Using this from ChatGPT

Connect this repository in ChatGPT and say: "Use E2 EBT and FORMS.md. Fill the forms I've been sent." ChatGPT should:

1. Find forms in Gmail (the Gmail connector): messages with PDF attachments that ask to complete, sign or return a form. Run `inbox` on them.
2. Gather answers with a source for each, written to `facts.json` for `gather.py facts`:
   - ChatGPT memory and earlier chats: name, preferred name, pronouns, preferred language, choices the applicant already made.
   - Gmail: the applicant's own sent mail (signature phone and email), agency notices (CIN, case numbers, mailing address used by the agency).
   - Chase (connector or a downloaded activity CSV through `gather.py chase`): income sources and amounts.
3. Show every proposed answer in one list and ask for a single yes or corrections. Sensitive values are shown masked.
4. Fill each form with `autofill.py fill` in the code tool and attach the drafts and checklists. Do not send, upload or sign anything; offer to share drafts with a case manager only when the applicant asks.

## Staying signed in to portals

`signin.mjs` keeps a saved browser sign-in on the applicant's own computer for ACCESS HRA, MyChart and my Social Security (`portals.json`). The applicant signs in once on the portal's own page, including any phone code; the script never reads or stores passwords, codes or cookies, and keeps each profile in `~/.e2ebt-browser/PORTAL` outside the repository.

```sh
node signin.mjs open accesshra
node signin.mjs status mychart
node signin.mjs forget my-ssa
```

Other scripts call `session(PORTAL)` to reuse the saved sign-in. When a portal asks again, run `open` again. In ChatGPT use the browser's secure sign-in handoff described in AGENTS.md; never put credentials in chat or files. MyChart and my Social Security addresses are starting points; confirm them the first time.

## Forms that have no filler yet

Public blanks found on organizations' own websites that still need a filler (flat PDFs whose typed underlines `flatform.py detect` does not find well) are listed in paperwork/catalog.json with their URLs: Fountain House Manhattan membership application, ACMH Health Home referral, Hebrew Free Loan Society general needs loan, SRLP membership application and DHS-13.

`python3 paperwork.py gaps` lists New York forms an applicant fills that have no filler yet. On a computer that can reach agency websites, `python3 paperwork.py blanks /private/blanks` downloads each public blank (no applicant data is sent) and drafts a filler in `library/drafts/` for review.

## Flat and scanned forms

Forms with no fillable boxes (printouts, scans, faxes) go through `flatform.py`:

```sh
python3 flatform.py detect /private/form.pdf --id new-form --out /private/preview.pdf
python3 flatform.py questions new-form
python3 flatform.py fill new-form /private/form.pdf /private/answers.json /private/draft.pdf --person PERSON
```

`detect` finds every answer space from the page's lines, boxes and check boxes (vector drawing, or the image for true scans) and reads labels from the PDF text or Tesseract OCR. The preview draws a rectangle around each space: blue for text, green for check boxes, dashed orange for conditional ("If YES", "optional"), red for signature, date signed, witness and office use. Every space is required unless the form says otherwise. `fill` wraps text to fit, marks check boxes with an X, pulls name, address, phone and date from confirmed shared answers, and puts the filler's `default` (for SSA, "Don't know") in any required space still empty, then lists those in the checklist for review. Signatures are never typed.

## A new form arrives

```sh
python3 autofill.py inbox /private/attachments --write
```

Every PDF is matched to a saved filler by hash. A new form gets a draft filler in
`library/drafts/form-<hash>.json`, named by hash because attachment names often
contain the applicant's name. A person (or assistant) checks the mapping against
the printed form, gives it a clear id and title, moves it to `library/`, sets
`reviewed` to true and opens a pull request. The inbox also warns when a "blank"
already contains someone's answers, or has no fillable boxes (use `forms.py discover`).

A scheduled assistant can run this daily: search mail for new PDF attachments
from organizations, download them to a private folder, run `inbox --write`, and
open a pull request with any new draft fillers. Attachments and filled drafts
never go in Git.

## Saved fillers

| Filler | Form | Notes |
| --- | --- | --- |
| `bcs-greater-heights-intake` | BCS Greater Heights Clubhouse intake packet | HIPAA page and clubhouse application. Consents stay for the applicant. |
| `fountain-house-core-referral` | Fountain House CORE Services referral + psychiatric attestation | Page 1 applicant details. Clinician page stays for the clinician. |
| `nys-clubhouse-application-2025` | NYS DOH Clubhouse Application Form (2025) | Used by Phoenix House and other clubhouses. Check boxes stay manual. |
| `nysed-foil-licensee-roster-attestation` | NYSED FOIL licensee roster attestation | The attestation itself is read and signed by the requestor. |
| `dhs-119-record-release` | DHS-119 (E) Record Release Authorization (09/29/2022) | Shelter history letter or case records. Consent boxes, signature and the witness or notary section stay for the applicant. |
| `vns-health-home-referral` | VNS Health Home referral sheet (rev 01.2024) | Needs a clean blank; matched by label. |
| `ssa-827` | SSA-827 Authorization to Disclose Information (06-2024) | Name, SSN, birthday, address, phone. Boxes named across editions; tested on the 11-2012 fillable edition. |
| `ssa-1696` | SSA-1696 Appointment of a Representative (12-2024) | Section 1 claimant name and SSN only. Not yet tested on a real blank. |
| `ssa-3373-bk` | SSA-3373-BK Function Report (fillable edition) | Name and SSN only; the rest is the claimant's own words. |
| `ssa-3373-bk-dds-copy` | SSA-3373-BK (02-2024) flat copy mailed by NYS DDS | 191 spaces from `flatform.py`; answers come from an interview in the claimant's words. |
| `callen-lorde-hipaa-release` | Callen-Lorde Health Information Release Form (2025-10) | Patient section only. Recipient, records, sensitive-information signatures and reason stay for the patient. |
| `callen-lorde-income-discount` | Callen-Lorde Application for Income-Based Discount | Name, birth date, yearly income and dependents. Proof choices, initial and signature stay for the patient. |
| `cbc-universal-referral` | CBC Universal Referral Form (Health Home, Pathway Home, Safe Options Support) | Pre-fills the applicant section for the referring provider. CIN and SSN only with `--allow`. |
| `nyc-supportive-housing-standard-application` | NYC Supportive Housing Standard Application for Leasing (7.15.2024) | Name, address, pronouns, contact, household size, birth date. Income, history and certifications need a person. |
| `nys-clubhouse-application-2025-cover` | NYS DOH Clubhouse Application (2025), public copy with a cover page | Same boxes as `nys-clubhouse-application-2025`, one page later. |

E-signature requests (Dropbox Sign, DocuSign, MyChart) and online intake forms
have no PDF to fill. Open them with the applicant or their case manager.
