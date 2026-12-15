"""Multi-role BPMN 2.0 models of NYC assistance processes.

Each process is one JSON spec in processes/specs/. This script checks the
specs, draws a BPMN 2.0 collaboration for each one (a pool per organization,
a lane per role, message flows between organizations) and writes the catalog.

    python3 processes.py build             # specs -> processes/bpmn/*.bpmn + processes/index.json + processes/CATALOG.md
    python3 processes.py find "food help"  # search the catalog
    python3 processes.py show ID           # who does what, documents, forms, portals, deadlines
    python3 processes.py show ID --role applicant

Specs are generic: no names, contact details or case data of any person.
"""
from pathlib import Path
import json, re, sys, xml.etree.ElementTree as E

ROOT = Path(__file__).resolve().parent
SPECS = ROOT / 'processes' / 'specs'
OUT = ROOT / 'processes' / 'bpmn'

B = 'http://www.omg.org/spec/BPMN/20100524/MODEL'
D = 'http://www.omg.org/spec/BPMN/20100524/DI'
C = 'http://www.omg.org/spec/DD/20100524/DC'
I = 'http://www.omg.org/spec/DD/20100524/DI'
for _p, _u in [('bpmn', B), ('bpmndi', D), ('dc', C), ('di', I)]:
    E.register_namespace(_p, _u)

# spec type -> (BPMN tag, event definition, width, height)
TYPES = {
    'start': ('startEvent', None, 36, 36),
    'start:message': ('startEvent', 'messageEventDefinition', 36, 36),
    'start:timer': ('startEvent', 'timerEventDefinition', 36, 36),
    'task': ('userTask', None, 140, 80),
    'manual': ('manualTask', None, 140, 80),
    'send': ('sendTask', None, 140, 80),
    'receive': ('receiveTask', None, 140, 80),
    'service': ('serviceTask', None, 140, 80),
    'call': ('callActivity', None, 140, 80),
    'xor': ('exclusiveGateway', None, 50, 50),
    'and': ('parallelGateway', None, 50, 50),
    'event': ('eventBasedGateway', None, 50, 50),
    'wait': ('intermediateCatchEvent', 'timerEventDefinition', 36, 36),
    'catch': ('intermediateCatchEvent', 'messageEventDefinition', 36, 36),
    'throw': ('intermediateThrowEvent', 'messageEventDefinition', 36, 36),
    'end': ('endEvent', None, 36, 36),
    'end:message': ('endEvent', 'messageEventDefinition', 36, 36),
}
MSG_SOURCES = {'send', 'throw', 'end:message', 'task', 'manual', 'service', 'call'}
MSG_TARGETS = {'receive', 'catch', 'start:message', 'task', 'manual', 'service', 'call'}
CATEGORIES = ['cash', 'food', 'health', 'mental-health', 'care-management', 'disability',
              'housing', 'shelter', 'utilities', 'transport', 'id-documents', 'legal',
              'work', 'money', 'community', 'how-to']
ID = re.compile(r'^[a-z0-9][a-z0-9-]*$')
STEP = re.compile(r'^[A-Za-z][A-Za-z0-9_]*$')
DURATION = re.compile(r'^P(\d+[YMWD])*(T(\d+[HMS])+)?$')
PRIVATE = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+|\b\d{3}-\d{2}-\d{4}\b|mail\.google\.com')


def load_specs():
    return [json.loads(p.read_text()) for p in sorted(SPECS.glob('*.json'))]


def known_ids():
    lib = {p.stem for p in (ROOT / 'library').glob('*.json')}
    portals = set()
    pj = ROOT / 'portals.json'
    if pj.exists():
        data = json.loads(pj.read_text())
        portals = set(data if isinstance(data, list) else data.get('portals', data))
    routes = set(json.loads((ROOT / 'src' / 'hra-blank.json').read_text())['routes'])
    return lib, portals, routes


def edges_of(step):
    for t in step.get('to', []):
        target, _, label = t.partition('|')
        yield target, label


def check(spec, all_ids, lib=frozenset(), portals=None, routes=frozenset()):
    """Return a list of problems with one spec (empty when valid)."""
    bad = []
    def need(ok, msg):
        if not ok:
            bad.append(spec.get('id', '?') + ': ' + msg)
    for k in ['id', 'title', 'summary', 'category', 'basis', 'pools', 'roles', 'steps', 'sources']:
        need(k in spec, 'missing ' + k)
    if bad:
        return bad
    need(ID.match(spec['id']) is not None, 'id must be lowercase-with-dashes')
    need(spec['category'] in CATEGORIES, 'unknown category ' + spec['category'])
    need(spec['basis'] in ('case-observed', 'public-guidance'), 'basis is case-observed or public-guidance')
    need(not PRIVATE.search(json.dumps(spec)), 'looks like an email address, SSN or mailbox link; keep specs generic')
    need(all(s.get('url', '').startswith('https://') for s in spec['sources']), 'sources need https urls')
    pools = {p['id']: p for p in spec['pools']}
    roles = {r['id']: r for r in spec['roles']}
    need(len(pools) == len(spec['pools']) and len(roles) == len(spec['roles']), 'duplicate pool or role id')
    for r in spec['roles']:
        need(r.get('pool') in pools, 'role %s has unknown pool' % r['id'])
    steps = {s['id']: s for s in spec['steps']}
    need(len(steps) == len(spec['steps']), 'duplicate step id')
    for s in spec['steps']:
        sid = s['id']
        need(STEP.match(sid) is not None, 'bad step id ' + sid)
        need(s.get('type') in TYPES, '%s has unknown type %s' % (sid, s.get('type')))
        need(s.get('role') in roles, '%s has unknown role %s' % (sid, s.get('role')))
        need(bool(s.get('name')), sid + ' needs a name')
        if s.get('type') == 'wait' or s.get('type') == 'start:timer':
            need(DURATION.match(s.get('timer', '')) is not None, sid + ' needs an ISO 8601 timer like P10D')
        if s.get('type') == 'call':
            need(s.get('process') in all_ids, '%s calls unknown process %s' % (sid, s.get('process')))
        if 'form' in s:
            need(s['form'] in lib, '%s names form %s that has no filler in library/' % (sid, s['form']))
        if 'portal' in s and portals is not None and portals:
            need(s['portal'] in portals, '%s names portal %s not in portals.json' % (sid, s['portal']))
        if 'route' in s:
            need(s['route'] in routes, '%s names HRA route %s not in src/hra-blank.json' % (sid, s['route']))
        dl = s.get('deadline')
        if dl:
            need(TYPES.get(s.get('type'), ('',))[0].endswith(('Task', 'Activity')), sid + ' deadline only on tasks')
            need(DURATION.match(dl.get('after', '')) is not None, sid + ' deadline.after must be ISO 8601')
            need(dl.get('to') in steps, sid + ' deadline.to unknown')
        for target, _ in edges_of(s):
            if target.startswith('@'):
                need(target[1:] in pools, '%s sends to unknown pool %s' % (sid, target))
                continue
            need(target in steps, '%s goes to unknown step %s' % (sid, target))
    if bad:
        return bad
    pool_of = lambda sid: roles[steps[sid]['role']]['pool']
    seq_in, seq_out = {k: 0 for k in steps}, {k: 0 for k in steps}
    for s in spec['steps']:
        for target, _ in edges_of(s):
            if target.startswith('@'):
                need(s['type'] in MSG_SOURCES, '%s cannot send a message' % s['id'])
                need(not any(r['pool'] == target[1:] for r in spec['roles']), '%s: message to a pool with lanes must name a step' % s['id'])
            elif pool_of(target) == pool_of(s['id']):
                seq_out[s['id']] += 1
                seq_in[target] += 1
            else:
                need(s['type'] in MSG_SOURCES, '%s cannot send a message to %s' % (s['id'], target))
                need(steps[target]['type'] in MSG_TARGETS, '%s cannot receive a message from %s' % (target, s['id']))
        if s.get('deadline'):
            need(pool_of(s['deadline']['to']) == pool_of(s['id']), s['id'] + ' deadline must stay in its pool')
            seq_in[s['deadline']['to']] += 1
    for sid, s in steps.items():
        t = s['type']
        if t.startswith('start'):
            need(seq_in[sid] == 0 and seq_out[sid] >= 1, sid + ' start needs a way out and no way in')
        elif t.startswith('end'):
            need(seq_out[sid] == 0 and seq_in[sid] >= 1, sid + ' end needs a way in and no way out')
        else:
            need(seq_in[sid] >= 1 and seq_out[sid] >= 1, sid + ' needs a way in and a way out within its pool')
        if t in ('xor', 'event') and seq_out[sid] > 1:
            labels = [l for tg, l in edges_of(s) if not tg.startswith('@') and pool_of(tg) == pool_of(sid)]
            need(all(labels), sid + ' label every branch')
    # each pool with steps: everything reachable from a start and able to reach an end
    for pid in pools:
        mine = [k for k in steps if pool_of(k) == pid]
        if not mine:
            continue
        fwd = {k: [t for t, _ in edges_of(steps[k]) if not t.startswith('@') and t in steps and pool_of(t) == pid] for k in mine}
        for k in mine:
            if steps[k].get('deadline'):
                fwd[k].append(steps[k]['deadline']['to'])
        starts = [k for k in mine if steps[k]['type'].startswith('start')]
        ends = {k for k in mine if steps[k]['type'].startswith('end')}
        need(starts and ends, 'pool %s needs a start and an end' % pid)
        seen = set(starts)
        todo = list(starts)
        while todo:
            for n in fwd[todo.pop()]:
                if n not in seen:
                    seen.add(n); todo.append(n)
        need(seen == set(mine), 'pool %s has steps no start reaches: %s' % (pid, sorted(set(mine) - seen)))
        back = {k: [a for a in mine if k in fwd[a]] for k in mine}
        seen = set(ends); todo = list(ends)
        while todo:
            for n in back[todo.pop()]:
                if n not in seen:
                    seen.add(n); todo.append(n)
        need(seen == set(mine), 'pool %s has steps that never finish: %s' % (pid, sorted(set(mine) - seen)))
    for rel in spec.get('related', []):
        need(rel in all_ids, 'related process %s unknown' % rel)
    return bad


def sub(parent, tag, ns=B, **attrs):
    return E.SubElement(parent, '{%s}%s' % (ns, tag), {k: str(v) for k, v in attrs.items() if v is not None})


def layout(spec):
    """Columns by longest path (back edges ignored), rows by lane."""
    steps = {s['id']: s for s in spec['steps']}
    order = [s['id'] for s in spec['steps']]
    succ = {k: [t for t, _ in edges_of(steps[k]) if t in steps] for k in order}
    for k in order:
        if steps[k].get('deadline'):
            succ[k].append(steps[k]['deadline']['to'])
    # drop back edges with a DFS in authoring order
    state, back = {}, set()
    def dfs(n):
        state[n] = 1
        for m in succ[n]:
            if state.get(m) == 1:
                back.add((n, m))
            elif m not in state:
                dfs(m)
        state[n] = 2
    sys.setrecursionlimit(10000)
    for k in order:
        if k not in state:
            dfs(k)
    col = {k: 0 for k in order}
    for _ in order:
        changed = False
        for a in order:
            for b in succ[a]:
                if (a, b) not in back and col[b] < col[a] + 1:
                    col[b] = col[a] + 1; changed = True
        if not changed:
            break
    return col, back


def diagram(spec):
    sid_ = spec['id']
    steps = {s['id']: s for s in spec['steps']}
    roles = {r['id']: r for r in spec['roles']}
    pool_of = lambda k: roles[steps[k]['role']]['pool']
    col, back = layout(spec)
    doc = E.Element('{%s}definitions' % B, id='Defs_' + sid_.replace('-', '_'),
                    targetNamespace='urn:e2ebt:processes', exporter='e2ebt processes.py', exporterVersion='1')
    collab = sub(doc, 'collaboration', id='Collab')
    doc_text = sub(collab, 'documentation')
    doc_text.text = spec['summary']
    procs, lanesets = {}, {}
    for p in spec['pools']:
        lanes = [r for r in spec['roles'] if r['pool'] == p['id']]
        if lanes:
            pr = E.Element('{%s}process' % B, id='Process_' + p['id'], name=p['name'], isExecutable='false')
            procs[p['id']] = pr
            lanesets[p['id']] = sub(pr, 'laneSet', id='LaneSet_' + p['id'])
        sub(collab, 'participant', id='Pool_' + p['id'], name=p['name'],
            processRef=('Process_' + p['id']) if lanes else None)
    # calledElement targets other definitions files; keep the reference readable
    els, lane_nodes = {}, {r: [] for r in roles}
    for s in spec['steps']:
        tag, evdef, _, _ = TYPES[s['type']]
        pr = procs[pool_of(s['id'])]
        el = sub(pr, tag, id=s['id'], name=s['name'],
                 calledElement=('Process_' + s['process']) if s['type'] == 'call' else None)
        notes = [s.get('note', '')]
        for key, label in [('form', 'Form filler: library/%s.json'), ('portal', 'Portal: %s (portals.json)'),
                           ('route', 'HRA route: node run.mjs route %s'), ('process', 'Process: processes/bpmn/%s.bpmn')]:
            if key in s:
                notes.append(label % s[key])
        notes = [n for n in notes if n]
        if notes:
            sub(el, 'documentation').text = ' | '.join(notes)
        els[s['id']] = el
        lane_nodes[s['role']].append(s['id'])
    flows, mflows, seq = [], [], 0
    def add_flow(a, b, label, boundary=None):
        nonlocal seq
        seq += 1
        fid = 'Flow_%d' % seq
        src = boundary if boundary is not None else els[a]
        sub(src, 'outgoing').text = fid
        sub(els[b], 'incoming').text = fid
        sub(procs[pool_of(a)], 'sequenceFlow', id=fid, sourceRef=src.get('id'), targetRef=b, name=label or None)
        flows.append((fid, a if boundary is None else src.get('id'), b, label))
    bounds_attached = {}
    for s in spec['steps']:
        for target, label in edges_of(s):
            if target.startswith('@'):
                mflows.append(('Msg_%d' % (len(mflows) + 1), s['id'], target, label))
            elif pool_of(target) == pool_of(s['id']):
                add_flow(s['id'], target, label)
            else:
                mflows.append(('Msg_%d' % (len(mflows) + 1), s['id'], target, label))
        if s.get('deadline'):
            dl = s['deadline']
            bid = s['id'] + '_deadline'
            be = sub(procs[pool_of(s['id'])], 'boundaryEvent', id=bid, name=dl.get('name', 'Deadline passes'),
                     attachedToRef=s['id'], cancelActivity='true' if dl.get('cancel', True) else 'false')
            ted = sub(be, 'timerEventDefinition', id=bid + '_def')
            sub(ted, 'timeDuration', id=bid + '_dur').text = dl['after']
            bounds_attached[bid] = s['id']
            els[bid] = be
            add_flow(s['id'], dl['to'], '', boundary=be)
    for s in spec['steps']:
        tag, evdef, _, _ = TYPES[s['type']]
        if evdef:
            d = sub(els[s['id']], evdef, id=s['id'] + '_def')
            if evdef == 'timerEventDefinition':
                sub(d, 'timeDuration', id=s['id'] + '_dur').text = s['timer']
    for mid, a, b, label in mflows:
        tgt = 'Pool_' + b[1:] if b.startswith('@') else b
        sub(collab, 'messageFlow', id=mid, sourceRef=a, targetRef=tgt, name=label or None)
    # BPMN wants element order: laneSet, flow nodes, sequence flows. Reorder children.
    for pr in procs.values():
        kids = list(pr)
        key = lambda e: (0 if e.tag.endswith('laneSet') else 2 if e.tag.endswith('sequenceFlow') else 1)
        for e in kids:
            pr.remove(e)
        for e in sorted(kids, key=key):
            pr.append(e)
        # incoming before outgoing inside each node, after documentation and before event definitions
        for node in pr:
            if node.tag.endswith(('laneSet', 'sequenceFlow')):
                continue
            ch = list(node)
            rank = lambda e: {'documentation': 0, 'incoming': 1, 'outgoing': 2}.get(e.tag.split('}')[1], 3)
            for e in ch:
                node.remove(e)
            for e in sorted(ch, key=rank):
                node.append(e)
    for p in spec['pools']:
        if p['id'] not in procs:
            continue
        for r in [r for r in spec['roles'] if r['pool'] == p['id']]:
            lane = sub(lanesets[p['id']], 'lane', id='Lane_' + r['id'], name=r['name'])
            for k in lane_nodes[r['id']]:
                sub(lane, 'flowNodeRef').text = k
                for bid, owner in bounds_attached.items():
                    if owner == k:
                        sub(lane, 'flowNodeRef').text = bid
    for pid, pr in procs.items():
        doc.append(pr)
    # ---- diagram interchange ----
    X0, COLW, ROWH, LANE_HDR, POOL_HDR, PAD = 150, 175, 115, 30, 30, 20
    lane_rows, y = {}, 40
    pool_box, lane_box, pos = {}, {}, {}
    ncols = max(col.values()) + 1
    width = POOL_HDR + LANE_HDR + 40 + ncols * COLW
    for p in spec['pools']:
        rs = [r for r in spec['roles'] if r['pool'] == p['id']]
        top = y
        if not rs:
            pool_box[p['id']] = (X0 - POOL_HDR - LANE_HDR, y, width, 70)
            y += 70 + 40
            continue
        for r in rs:
            stacks = {}
            for k in lane_nodes[r['id']]:
                stacks.setdefault(col[k], []).append(k)
            rows = max([len(v) for v in stacks.values()] or [1])
            h = rows * ROWH + PAD
            lane_box[r['id']] = (X0 - LANE_HDR, y, width - POOL_HDR, h)
            for c, ks in stacks.items():
                for i, k in enumerate(ks):
                    _, _, w, hh = TYPES[steps[k]['type']]
                    cx = X0 + 40 + c * COLW + 70
                    cy = y + PAD // 2 + i * ROWH + ROWH // 2
                    pos[k] = (cx - w // 2, cy - hh // 2, w, hh)
            y += h
        pool_box[p['id']] = (X0 - POOL_HDR - LANE_HDR, top, width, y - top)
        y += 40
    plane = sub(sub(doc, 'BPMNDiagram', D, id='Diagram'), 'BPMNPlane', D, id='Plane', bpmnElement='Collab')
    def shape(el_id, box, horizontal=None, label=False):
        s = sub(plane, 'BPMNShape', D, id=el_id + '_di', bpmnElement=el_id, isHorizontal=horizontal)
        sub(s, 'Bounds', C, x=box[0], y=box[1], width=box[2], height=box[3])
        if label:
            sub(sub(s, 'BPMNLabel', D), 'Bounds', C, x=box[0] + box[2] // 2 - 60, y=box[1] + box[3] + 4, width=120, height=40)
    for p in spec['pools']:
        shape('Pool_' + p['id'], pool_box[p['id']], 'true')
    for r in spec['roles']:
        if r['id'] in lane_box:
            shape('Lane_' + r['id'], lane_box[r['id']], 'true')
    for k, s in steps.items():
        shape(k, pos[k], label=TYPES[s['type']][2] < 100)
    for bid, owner in bounds_attached.items():
        x, yy, w, h = pos[owner]
        pos[bid] = (x + w - 48, yy + h - 18, 36, 36)
        shape(bid, pos[bid], label=True)
    def mid(k):
        x, yy, w, h = pos[k]
        return x + w // 2, yy + h // 2
    def edge(fid, a, b, msg=False, label=''):
        e = sub(plane, 'BPMNEdge', D, id=fid + '_di', bpmnElement=fid)
        ax, ay = mid(a)
        if msg:
            if b.startswith('@'):
                px, py, pw, ph = pool_box[b[1:]]
                bx, by_top, by_bot = ax, py, py + ph
            else:
                bx, _ = mid(b)
                bxx, byy, bw, bh = pos[b]
                by_top, by_bot = byy, byy + bh
            sx, sy, sw, sh = pos[a]
            if by_top > sy:
                p1, p2 = (ax, sy + sh), (bx, by_top)
            else:
                p1, p2 = (ax, sy), (bx, by_bot)
            pts = [p1, p2] if p1[0] == p2[0] else [p1, (p1[0], (p1[1] + p2[1]) // 2), (p2[0], (p1[1] + p2[1]) // 2), p2]
        else:
            bx, by = mid(b)
            sx, sy, sw, sh = pos[a]
            tx, ty, tw, th = pos[b]
            if (a, b) in back or tx + tw // 2 <= sx + sw // 2:
                low = max(sy + sh, ty + th) + 18
                pts = [(ax, sy + sh), (ax, low), (bx, low), (bx, ty + th)]
            elif ay == by and any(col[a] < col[k] < col[b] and pos[k][1] <= ay <= pos[k][1] + pos[k][3] for k in pos if k in col):
                low = sy + sh + 14
                pts = [(ax, sy + sh), (ax, low), (bx, low), (bx, ty + th)]
            elif ay == by:
                pts = [(sx + sw, ay), (tx, by)]
            elif a in steps and TYPES[steps[a]['type']][2] == 50 and by > ay:
                pts = [(ax, sy + sh), (ax, by), (tx, by)]
            else:
                mx = tx - 25
                pts = [(sx + sw, ay), (mx, ay), (mx, by), (tx, by)]
        for px, py in pts:
            sub(e, 'waypoint', I, x=px, y=py)
        if label:
            (u, v), (w2, z) = pts[0], pts[1]
            lx, ly = (u + 4, v - 16) if v == z else (u + 6, z - 16 if len(pts) == 3 else (v + 2 if z > v else v - 16))
            sub(sub(e, 'BPMNLabel', D), 'Bounds', C, x=lx, y=ly, width=90, height=14)
    for fid, a, b, label in flows:
        edge(fid, a, b, label=label)
    for mid_, a, b, label in mflows:
        edge(mid_, a, b, msg=True, label=label)
    ids = [e.get('id') for e in doc.iter() if e.get('id')]
    assert len(ids) == len(set(ids)), spec['id'] + ' duplicate ids'
    E.indent(doc)
    return E.tostring(doc, encoding='utf-8', xml_declaration=True)


def catalog_row(spec):
    return {k: spec.get(k) for k in ['id', 'title', 'category', 'basis', 'summary', 'who', 'agencies', 'documents',
                                      'deadlines', 'tips', 'related', 'sources']} | {
        'roles': [r['name'] for r in spec['roles']],
        'forms': sorted({s['form'] for s in spec['steps'] if 'form' in s}),
        'portals': sorted({s['portal'] for s in spec['steps'] if 'portal' in s}),
        'routes': sorted({s['route'] for s in spec['steps'] if 'route' in s}),
        'bpmn': 'processes/bpmn/%s.bpmn' % spec['id'],
    }


def build():
    specs = load_specs()
    ids = {s['id'] for s in specs}
    assert len(ids) == len(specs), 'duplicate process ids'
    lib, portals, routes = known_ids()
    problems = [p for s in specs for p in check(s, ids, lib, portals, routes)]
    if problems:
        sys.exit('\n'.join(problems))
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob('*.bpmn'):
        if old.stem not in ids:
            old.unlink()
    for s in specs:
        (OUT / (s['id'] + '.bpmn')).write_bytes(diagram(s))
    rows = [catalog_row(s) for s in specs]
    (ROOT / 'processes' / 'index.json').write_text(json.dumps(rows, ensure_ascii=False, indent=1) + '\n')
    lines = ['# Process catalog', '', 'Generated by `python3 processes.py build` from `processes/specs/`. '
             'Open any `.bpmn` file in [bpmn.io](https://demo.bpmn.io/) or Camunda Modeler.', '']
    for cat in CATEGORIES:
        mine = [r for r in rows if r['category'] == cat]
        if not mine:
            continue
        lines += ['## ' + cat.replace('-', ' ').capitalize(), '', '| Process | Roles | Forms and portals | Basis |', '| --- | --- | --- | --- |']
        for r in mine:
            fp = ', '.join(['`%s`' % f for f in r['forms']] + ['portal `%s`' % p for p in r['portals']] + ['route `%s`' % x for x in r['routes']]) or '-'
            lines.append('| [%s](bpmn/%s.bpmn) | %s | %s | %s |' % (r['title'], r['id'], ', '.join(r['roles']), fp,
                                                                  'seen in a real case' if r['basis'] == 'case-observed' else 'public guidance'))
        lines.append('')
    (ROOT / 'processes' / 'CATALOG.md').write_text('\n'.join(lines))
    print(len(specs), 'processes,', sum(len(s['steps']) for s in specs), 'steps')


def words(s):
    return set(re.findall(r'[a-z0-9]+', s.lower()))


def find(query):
    rows = json.loads((ROOT / 'processes' / 'index.json').read_text())
    q = words(query)
    scored = []
    for r in rows:
        text = ' '.join([r['id'], r['title'], r['summary'], r['category'], ' '.join(r.get('agencies') or []),
                         ' '.join(r.get('documents') or []), ' '.join(r['forms'])])
        hit = len(q & words(text))
        if hit:
            scored.append((-hit, r['id'], r['title']))
    return [[i, t] for _, i, t in sorted(scored)]


def show(pid, role=None):
    spec = json.loads((SPECS / (pid + '.json')).read_text())
    roles = {r['id']: r['name'] for r in spec['roles']}
    out = {'id': spec['id'], 'title': spec['title'], 'summary': spec['summary'], 'who': spec.get('who'),
           'documents': spec.get('documents', []), 'deadlines': spec.get('deadlines', []), 'tips': spec.get('tips', []),
           'sources': spec['sources'], 'steps': []}
    for s in spec['steps']:
        if role and s['role'] != role:
            continue
        if s['type'] in ('xor', 'and', 'event') and not role:
            branches = [l for _, l in edges_of(s) if l]
            out['steps'].append({'who': roles[s['role']], 'decision': s['name'], 'options': branches})
            continue
        if s['type'] in ('xor', 'and', 'event', 'start', 'end'):
            continue
        item = {'who': roles[s['role']], 'step': s['name']}
        for k in ('note', 'form', 'portal', 'route', 'process', 'timer'):
            if k in s:
                item[k] = s[k]
        if s.get('deadline'):
            item['deadline'] = s['deadline']['after']
        out['steps'].append(item)
    return out


if __name__ == '__main__':
    cmd, *args = sys.argv[1:] or ['build']
    if cmd == 'build':
        build()
    elif cmd == 'find':
        print(json.dumps(find(' '.join(args)), indent=1))
    elif cmd == 'show':
        role = args[args.index('--role') + 1] if '--role' in args else None
        print(json.dumps(show(args[0], role), ensure_ascii=False, indent=1))
    else:
        sys.exit(__doc__)
