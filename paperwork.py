"""Every form and document New York assistance processes ask for, in one catalog.

paperwork/catalog.json lists official forms, notices, guides and supporting
documents for HRA Cash Assistance, SNAP and ABAWD, emergency grants, Medicaid,
supportive housing (2010e / CAPS), CityFHEPS, Section 8 and NYCHA, DHS shelter,
HASA, Health Homes and SPOA, IDs and transit, SSA disability representation,
legal services intake, releases and HUD homelessness documentation. Each entry
says who fills it, which process in processes/ uses it, and whether a filler
exists in library/.

    python3 paperwork.py find "shelter history"
    python3 paperwork.py show dhs-119
    python3 paperwork.py process supportive-housing-2010e    # everything one process asks for
    python3 paperwork.py gaps                                # applicant forms with no filler yet
    python3 paperwork.py build                               # check the catalog, write paperwork/CATALOG.md
    python3 paperwork.py blanks /private/blanks [ID ...]     # download public blanks, draft fillers in library/drafts

The catalog is generic. It holds no names, contact details or case data.
Research notes behind it are in paperwork/research/. New York only.
"""
from pathlib import Path
import json, re, sys

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / 'paperwork' / 'catalog.json'
OUT = ROOT / 'paperwork' / 'CATALOG.md'
KINDS = {'form', 'guide', 'notice', 'document', 'requirement'}
WHO = {'applicant', 'provider', 'landlord', 'agency', 'third-party', 'representative'}
STATUS = {'verified', 'partial', 'uncertain'}
ID = re.compile(r'^[a-z0-9][a-z0-9-]*$')
URL = re.compile(r'https?://\S+')
PRIVATE = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+|\b\d{3}-\d{2}-\d{4}\b|mail\.google\.com')


def load():
    return json.loads(CATALOG.read_text())


def process_ids():
    return {p.stem for p in (ROOT / 'processes' / 'specs').glob('*.json')}


def filler_ok(ref):
    if ref is None:
        return True
    if ref.endswith('.py') or ' ' in ref:
        return (ROOT / ref.split()[0]).exists()
    return (ROOT / 'library' / f'{ref}.json').exists()


def check(entries):
    """Return a list of problems; empty means the catalog is consistent."""
    errors, seen, procs = [], set(), process_ids()
    for e in entries:
        i = e.get('id', '?')
        if not ID.match(i) or i in seen:
            errors.append(f'{i}: bad or duplicate id')
        seen.add(i)
        if not e.get('title'):
            errors.append(f'{i}: no title')
        if e.get('kind') not in KINDS:
            errors.append(f'{i}: kind must be one of {sorted(KINDS)}')
        if e.get('status') not in STATUS:
            errors.append(f'{i}: status must be one of {sorted(STATUS)}')
        for w in e.get('who', []):
            if w not in WHO:
                errors.append(f'{i}: unknown filler role {w}')
        for p in e.get('processes', []):
            if p not in procs:
                errors.append(f'{i}: unknown process {p}')
        if not filler_ok(e.get('filler')):
            errors.append(f'{i}: filler {e["filler"]} not found')
        for u in e.get('urls', []):
            if not u.startswith('https://') and not u.startswith('http://'):
                errors.append(f'{i}: bad url {u}')
        text = URL.sub('', json.dumps({k: v for k, v in e.items() if k != 'urls'}))
        if PRIVATE.search(text):
            errors.append(f'{i}: looks like personal data')
    return errors


def words(s):
    return set(re.findall(r'[a-z0-9]+', s.lower()))


def find(query, entries=None):
    q = words(query)
    scored = []
    for e in entries or load():
        hay = words(' '.join([e['id'], e.get('number', ''), e['title'], e.get('issuer', ''),
                              e.get('notes', ''), e.get('area', ''), ' '.join(e.get('processes', []))]))
        score = len(q & hay)
        if score:
            scored.append((-score, e['id'], e))
    return [e for _, _, e in sorted(scored, key=lambda t: t[:2])]


def for_process(pid, entries=None):
    return [e for e in entries or load() if pid in e.get('processes', [])]


def gaps(entries=None):
    """Forms the applicant fills (or signs) that have no saved filler yet."""
    return [e for e in entries or load()
            if e['kind'] == 'form' and 'applicant' in e.get('who', []) and not e.get('filler')]


def blank_url(e):
    return next((u for u in e.get('urls', []) if u.lower().split('?')[0].endswith('.pdf')), None)


def fetch(url, dest):
    import urllib.request
    req = urllib.request.Request(url, headers={'User-Agent': 'e2ebt-blank-fetcher (reusable form fillers)'})
    with urllib.request.urlopen(req, timeout=60) as r:
        dest.write_bytes(r.read())


def blanks(folder, ids=(), entries=None, get=fetch):
    """Download public blank PDFs for applicant forms with no filler and draft a filler for each.

    Blanks go to `folder`, which must be outside the repository. Drafts go to
    library/drafts/ unreviewed: check each against the printed form, then move it
    to library/ with reviewed true (FORMS.md). No applicant data is sent or used.
    """
    import autofill
    folder = Path(folder).resolve()
    if ROOT in folder.parents or folder == ROOT:
        raise SystemExit('Keep blanks outside the repository')
    folder.mkdir(parents=True, exist_ok=True)
    todo = [e for e in gaps(entries) if blank_url(e) and (not ids or e['id'] in ids)]
    report = []
    for e in todo:
        path = folder / f"{e['id']}.pdf"
        try:
            if not path.exists():
                get(blank_url(e), path)
            spec = autofill.learn(str(path), e['id'], e['title'], e.get('issuer', ''), blank_url(e))
            if spec['prefilledInBlank']:
                report.append({'id': e['id'], 'result': 'not blank: has answers already, skipped'})
                continue
            autofill.save(spec, autofill.LIBRARY / 'drafts')
            report.append({'id': e['id'], 'result': f"draft with {len(spec['fields'])} mapped boxes"
                           if spec['blank']['fillable'] else 'flat PDF: needs the scanned-form filler'})
        except Exception as err:  # blocked download, not a PDF, locked file
            report.append({'id': e['id'], 'result': f'failed: {err}'})
    return report


def line(e):
    tag = e.get('number') or ''
    fill = f" filler: {e['filler']}" if e.get('filler') else ''
    return f"{e['id']:44} {tag[:16]:16} {e['title'][:70]}{fill}"


def markdown(entries):
    rows = ['# Paperwork catalog (New York)', '',
            'Generated by `python3 paperwork.py build` from `paperwork/catalog.json`. Do not edit by hand.', '',
            f'{len(entries)} entries: '
            + ', '.join(f"{sum(e['kind'] == k for e in entries)} {k}s" for k in sorted(KINDS)) + '. '
            + f"{sum(1 for e in entries if e.get('filler'))} have a filler; "
            + f"{len(gaps(entries))} applicant forms still need one.", '',
            'Who: applicant, provider (clinician, caseworker, program), landlord, agency, third-party, representative. '
            'Status: verified against an official page on the research date, partial, or uncertain (confirm first).', '']
    areas = {}
    for e in entries:
        areas.setdefault(e.get('area') or 'Other', []).append(e)
    for area in sorted(areas):
        rows += [f'## {area}', '', '| Form | Title | Who | Processes | Filler | Status |', '|---|---|---|---|---|---|']
        for e in areas[area]:
            title = e['title'].replace('|', '/')
            if e.get('urls'):
                title = f"[{title}]({e['urls'][0]})"
            rows.append(f"| {e.get('number', '').replace('|', '/') or '-'} | {title} | {', '.join(e.get('who', [])) or '-'} | "
                        f"{', '.join(e.get('processes', [])) or '-'} | {e.get('filler') or '-'} | {e['status']} |")
        rows.append('')
    return '\n'.join(rows) + '\n'


def build():
    entries = load()
    errors = check(entries)
    if errors:
        raise SystemExit('\n'.join(errors))
    OUT.write_text(markdown(entries))
    return len(entries)


def main(argv):
    cmd, *args = argv or ['build']
    if cmd == 'build':
        print(f'{build()} entries checked; wrote {OUT.relative_to(ROOT)}')
    elif cmd == 'find':
        for e in find(' '.join(args))[:25]:
            print(line(e))
    elif cmd == 'show':
        e = next((x for x in load() if x['id'] == args[0]), None)
        print(json.dumps(e, indent=1, ensure_ascii=False) if e else f'No entry {args[0]}')
    elif cmd == 'process':
        for e in for_process(args[0]):
            print(line(e))
    elif cmd == 'blanks':
        for r in blanks(args[0], args[1:]):
            print(f"{r['id']:44} {r['result']}")
    elif cmd == 'gaps':
        for e in gaps():
            print(line(e))
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
