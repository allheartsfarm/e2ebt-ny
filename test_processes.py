import json, unittest, xml.etree.ElementTree as E
from pathlib import Path
import processes as P

B = '{%s}' % P.B


class Processes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.specs = P.load_specs()
        cls.ids = {s['id'] for s in cls.specs}
        cls.known = P.known_ids()

    def test_specs_valid(self):
        self.assertGreaterEqual(len(self.specs), 40)
        self.assertEqual(len(self.ids), len(self.specs))
        for s in self.specs:
            self.assertEqual(P.check(s, self.ids, *self.known), [], s['id'])

    def test_bpmn_files_current(self):
        for s in self.specs:
            path = P.OUT / (s['id'] + '.bpmn')
            self.assertEqual(path.read_bytes(), P.diagram(s), s['id'] + ': run python3 processes.py build')
        self.assertEqual({p.stem for p in P.OUT.glob('*.bpmn')}, self.ids)
        rows = json.loads((P.ROOT / 'processes' / 'index.json').read_text())
        self.assertEqual(rows, [P.catalog_row(s) for s in self.specs])

    def test_collaboration_is_multi_role(self):
        for s in self.specs:
            doc = E.fromstring(P.diagram(s))
            lanes = doc.findall('.//' + B + 'lane')
            self.assertGreaterEqual(len(lanes), 2, s['id'])
            ids = {e.get('id') for e in doc.iter() if e.get('id')}
            for f in doc.iter(B + 'messageFlow'):
                self.assertIn(f.get('sourceRef'), ids)
                self.assertIn(f.get('targetRef'), ids)
            for f in doc.iter(B + 'sequenceFlow'):
                self.assertIn(f.get('sourceRef'), ids)
                self.assertIn(f.get('targetRef'), ids)
            shapes = {e.get('bpmnElement') for e in doc.iter('{%s}BPMNShape' % P.D)}
            nodes = {e.get('id') for pr in doc.iter(B + 'process') for e in pr if not e.tag.endswith(('laneSet', 'sequenceFlow'))}
            self.assertEqual(nodes - shapes, set(), s['id'] + ' missing diagram shapes')

    def test_checker_catches_mistakes(self):
        s = json.loads(json.dumps(next(x for x in self.specs if x['id'] == 'fair-hearing')))
        s['steps'][1]['to'] = ['nowhere']
        self.assertTrue(P.check(s, self.ids, *self.known))
        s = json.loads(json.dumps(next(x for x in self.specs if x['id'] == 'fair-hearing')))
        s['summary'] += ' Contact someone@example.org'
        self.assertTrue(any('generic' in p for p in P.check(s, self.ids, *self.known)))
        s = json.loads(json.dumps(next(x for x in self.specs if x['id'] == 'clubhouse-application')))
        s['steps'][3]['form'] = 'no-such-form'
        self.assertTrue(any('filler' in p for p in P.check(s, self.ids, *self.known)))

    def test_find_and_show(self):
        self.assertEqual(P.find('fair hearing')[0][0], 'fair-hearing')
        self.assertIn('snap-application', [i for i, _ in P.find('SNAP denied')])
        shown = P.show('clubhouse-application', 'applicant')
        self.assertTrue(shown['steps'])
        self.assertTrue(all(st['who'] == 'Applicant' for st in shown['steps']))


if __name__ == '__main__':
    unittest.main()
