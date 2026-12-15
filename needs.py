"""New York needs map: when someone asks for one thing, what else they probably need.

People ask for the one thing they know about. Someone asking for a shelter bed
usually also needs Cash Assistance, a shelter history letter, a place for their
belongings and a phone, and rarely knows to ask. needs/graph.json lists the
needs (each pointing to the processes in processes/) and the links between
them, each with a plain reason. Links can depend on a situation (disability,
homeless, adult without children) that is asked about before the link is offered.

    python3 needs.py find "lost my apartment"          # which needs a request is about
    python3 needs.py related shelter                     # what else to offer, best first
    python3 needs.py related shelter food --have cash --yes disability --no adult-without-children
    python3 needs.py paperwork supportive-housing        # forms and documents for a need
    python3 needs.py build                               # check the map, write needs/MAP.md

Offer at most one related need per turn, as a yes or no question, and only
after the person's own request is handled. New York only. Generic: no personal data.
"""
from pathlib import Path
import json, re, sys

ROOT = Path(__file__).resolve().parent
GRAPH = ROOT / 'needs' / 'graph.json'
OUT = ROOT / 'needs' / 'MAP.md'
ID = re.compile(r'^[a-z0-9][a-z0-9-]*$')
PRIVATE = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+|\b\d{3}-\d{2}-\d{4}\b')


def load():
    return json.loads(GRAPH.read_text())


def check(g):
    """Return a list of problems; empty means the map is consistent."""
    errors = []
    procs = {p.stem for p in (ROOT / 'processes' / 'specs').glob('*.json')}
    try:
        import paperwork
        papers = {e['id'] for e in paperwork.load()}
    except Exception as e:  # catalog missing or broken
        errors.append(f'paperwork catalog: {e}')
        papers = set()
    ids = [n['id'] for n in g['needs']]
    if len(ids) != len(set(ids)):
        errors.append('duplicate need ids')
    for n in g['needs']:
        if not ID.match(n['id']):
            errors.append(f"{n['id']}: bad id")
        if not n.get('processes'):
            errors.append(f"{n['id']}: no processes")
        for p in n.get('processes', []):
            if p not in procs:
                errors.append(f"{n['id']}: unknown process {p}")
        for d in n.get('paperwork', []):
            if papers and d not in papers:
                errors.append(f"{n['id']}: unknown paperwork {d}")
        if not n.get('words'):
            errors.append(f"{n['id']}: no words")
    covered = {p for n in g['needs'] for p in n['processes']}
    for p in sorted(procs - covered - {'start-here'}):
        errors.append(f'process {p} is not reachable from any need')
    seen = set()
    for l in g['links']:
        key = (l['from'], l['to'])
        if l['from'] not in ids or l['to'] not in ids:
            errors.append(f'link {key}: unknown need')
        if l['from'] == l['to'] or key in seen:
            errors.append(f'link {key}: self or duplicate')
        seen.add(key)
        if not l.get('why'):
            errors.append(f'link {key}: no reason')
        for s in l.get('when', []):
            if s not in g['situations']:
                errors.append(f'link {key}: unknown situation {s}')
    if PRIVATE.search(json.dumps(g)):
        errors.append('looks like personal data')
    return errors


def tokens(s):
    return re.findall(r'[a-z0-9()]+', s.lower())


def find(text, g=None):
    """Needs a request is about, best first. Phrases count more than single words."""
    g = g or load()
    low = ' ' + ' '.join(tokens(text)) + ' '
    scored = []
    for i, n in enumerate(g['needs']):
        score = 0
        for w in n['words']:
            phrase = ' ' + ' '.join(tokens(w)) + ' '
            if phrase in low:
                score += 2 if ' ' in phrase.strip() else 1
        if score:
            scored.append((-score, i, n))
    return [n for _, _, n in sorted(scored, key=lambda t: t[:2])]


def related(asked, have=(), yes=(), no=(), g=None, limit=3):
    """What else to offer for the needs in `asked`.

    have: needs already handled or in progress (never offered).
    yes / no: situations known to apply or not. A link whose situation is
    unknown is still returned, with `askFirst` naming the situation question.
    Needs pointed to by more of the asked needs come first.
    """
    g = g or load()
    by_id = {n['id']: n for n in g['needs']}
    asked, have, yes, no = list(asked), set(have), set(yes), set(no)
    for a in asked:
        if a not in by_id:
            raise ValueError(f'unknown need {a}')
    out = {}
    for order, l in enumerate(g['links']):
        if l['from'] not in asked or l['to'] in asked or l['to'] in have:
            continue
        when = set(l.get('when', []))
        if when & no:
            continue
        item = out.setdefault(l['to'], {'need': l['to'], 'name': by_id[l['to']]['name'],
                                        'offer': by_id[l['to']]['offer'], 'processes': by_id[l['to']]['processes'],
                                        'because': [], 'askFirst': [], 'order': order})
        item['because'].append({'from': l['from'], 'why': l['why']})
        for s in sorted(when - yes):
            q = g['situations'][s]
            if q not in item['askFirst']:
                item['askFirst'].append(q)
    for item in out.values():
        # A need is unconditional if any link to it needs no unknown situation.
        conditional = all(set(l.get('when', [])) - yes for l in g['links']
                          if l['from'] in asked and l['to'] == item['need'])
        if not conditional:
            item['askFirst'] = []
    ranked = sorted(out.values(), key=lambda x: (-len(x['because']), bool(x['askFirst']), x['order']))
    for x in ranked:
        x.pop('order')
    return ranked[:limit] if limit else ranked


def paperwork_for(need, g=None):
    import paperwork
    g = g or load()
    n = next((x for x in g['needs'] if x['id'] == need), None)
    if n is None:
        raise ValueError(f'unknown need {need}')
    entries = paperwork.load()
    picked = [e for e in entries if e['id'] in n.get('paperwork', [])]
    picked += [e for e in entries if set(e.get('processes', [])) & set(n['processes']) and e not in picked]
    return picked


def markdown(g):
    rows = ['# New York needs map', '',
            'Generated by `python3 needs.py build` from `needs/graph.json`. Do not edit by hand.', '',
            'When someone asks for one thing, they often need others they do not know to ask about. '
            'Offer one related need at a time, after their own request is handled.', '',
            '```mermaid', 'graph LR']
    for n in g['needs']:
        rows.append(f'  {n["id"].replace("-", "_")}["{n["name"]}"]')
    for l in g['links']:
        arrow = '-.->' if l.get('when') else '-->'
        rows.append(f'  {l["from"].replace("-", "_")} {arrow} {l["to"].replace("-", "_")}')
    rows += ['```', '', 'Dotted arrows apply only in a situation: '
             + '; '.join(f'**{k}**: {v}' for k, v in g['situations'].items()) + '.', '']
    names = {n['id']: n['name'] for n in g['needs']}
    for n in g['needs']:
        rows += [f'## {n["name"]} (`{n["id"]}`)', '']
        if n.get('offer'):
            rows.append(f'Ask: "{n["offer"]}"')
        rows.append('Processes: ' + ', '.join(f'`{p}`' for p in n['processes']))
        rows.append('')
        outs = [l for l in g['links'] if l['from'] == n['id']]
        for l in outs:
            cond = f' (only if {", ".join(l["when"])})' if l.get('when') else ''
            rows.append(f'- Also offer **{names[l["to"]]}**{cond}: {l["why"]}')
        rows.append('')
    return '\n'.join(rows) + '\n'


def build():
    g = load()
    errors = check(g)
    if errors:
        raise SystemExit('\n'.join(errors))
    OUT.write_text(markdown(g))
    return len(g['needs']), len(g['links'])


def _flags(args, name):
    out, rest, i = [], [], 0
    while i < len(args):
        if args[i] == name and i + 1 < len(args):
            out += args[i + 1].split(',')
            i += 2
        else:
            rest.append(args[i])
            i += 1
    return out, rest


def main(argv):
    cmd, *args = argv or ['build']
    if cmd == 'build':
        n, l = build()
        print(f'{n} needs, {l} links checked; wrote {OUT.relative_to(ROOT)}')
    elif cmd == 'find':
        for n in find(' '.join(args)):
            print(f"{n['id']:20} {n['name']}  ->  {', '.join(n['processes'])}")
    elif cmd == 'related':
        have, args = _flags(args, '--have')
        yes, args = _flags(args, '--yes')
        no, args = _flags(args, '--no')
        print(json.dumps(related(args, have, yes, no, limit=0), indent=1, ensure_ascii=False))
    elif cmd == 'paperwork':
        import paperwork
        for e in paperwork_for(args[0]):
            print(paperwork.line(e))
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
