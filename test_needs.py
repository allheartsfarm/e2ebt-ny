import json
import tempfile
import unittest
from pathlib import Path

import pymupdf

import needs
import paperwork


class NeedsMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = needs.load()

    def test_map_is_consistent_and_current(self):
        self.assertEqual(needs.check(self.g), [])
        self.assertEqual(needs.OUT.read_text(), needs.markdown(self.g), 'run python3 needs.py build')

    def test_find_reads_plain_requests(self):
        self.assertEqual(needs.find('I need a shelter bed tonight')[0]['id'], 'shelter')
        self.assertEqual(needs.find('my storage unit is going to auction')[0]['id'], 'storage')
        self.assertIn('work-rules', [n['id'] for n in needs.find('HRA says I have to log my job search')])
        self.assertEqual(needs.find('nothing relevant here at all'), [])

    def test_related_skips_what_is_handled_and_ranks_shared_needs_first(self):
        out = needs.related(['shelter'], have=['cash'], limit=0)
        ids = [x['need'] for x in out]
        self.assertNotIn('cash', ids)
        self.assertNotIn('shelter', ids)
        self.assertIn('shelter-proof', ids)
        self.assertIn('storage', ids)
        both = needs.related(['shelter', 'supportive-housing'], limit=0)
        top = {x['need']: x for x in both[:3]}
        self.assertIn('shelter-proof', top)  # pointed to by both asks
        self.assertEqual(len(top['shelter-proof']['because']), 2)
        self.assertGreaterEqual(len(both[0]['because']), len(both[-1]['because']))
        self.assertEqual(len(needs.related(['shelter'])), 3)

    def test_situations_gate_links(self):
        unknown = {x['need']: x for x in needs.related(['food'], limit=0)}
        self.assertTrue(unknown['work-rules']['askFirst'])
        known = {x['need']: x for x in needs.related(['food'], yes=['adult-without-children'], limit=0)}
        self.assertEqual(known['work-rules']['askFirst'], [])
        self.assertNotIn('work-rules', [x['need'] for x in needs.related(['food'], no=['adult-without-children'], limit=0)])
        with self.assertRaises(ValueError):
            needs.related(['not-a-need'])

    def test_every_process_reachable_and_paperwork_resolves(self):
        procs = {p for n in self.g['needs'] for p in n['processes']}
        specs = {p.stem for p in (needs.ROOT / 'processes' / 'specs').glob('*.json')}
        self.assertEqual(specs - procs, {'start-here'})
        docs = needs.paperwork_for('supportive-housing')
        self.assertIn('hra-2010e', [e['id'] for e in docs])


class Paperwork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = paperwork.load()

    def test_catalog_is_consistent_and_current(self):
        self.assertEqual(paperwork.check(self.entries), [])
        self.assertEqual(paperwork.OUT.read_text(), paperwork.markdown(self.entries), 'run python3 paperwork.py build')
        self.assertGreater(len(self.entries), 250)

    def test_covers_the_processes_people_ask_about(self):
        for pid in ['hra-cash-assistance-application', 'hra-employment-requirements', 'supportive-housing-2010e',
                    'cityfheps-voucher', 'dhs-single-adult-shelter', 'ssa-disability-with-representative',
                    'advocacy-legal-intake', 'medicaid-application', 'one-shot-deal', 'fair-hearing']:
            self.assertTrue(paperwork.for_process(pid, self.entries), pid)
        found = [e['id'] for e in paperwork.find('shelter history letter', self.entries)]
        self.assertIn('dhs-119', found[:5])

    def test_check_catches_bad_entries(self):
        bad = [dict(self.entries[0], id='x', processes=['nope'], filler='missing-filler', kind='?', notes='a@b.org')]
        errors = ' '.join(paperwork.check(bad))
        for word in ['unknown process', 'filler', 'kind', 'personal data']:
            self.assertIn(word, errors)

    def test_gaps_are_applicant_forms_without_fillers(self):
        for e in paperwork.gaps(self.entries):
            self.assertEqual(e['kind'], 'form')
            self.assertIn('applicant', e['who'])
            self.assertFalse(e.get('filler'))

    def test_blanks_drafts_fillers_outside_the_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'src.pdf'
            with pymupdf.open() as doc:
                page = doc.new_page()
                for i, name in enumerate(['First Name', 'Last Name', 'Signature']):
                    w = pymupdf.Widget()
                    w.field_name = w.field_label = name
                    w.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
                    w.rect = pymupdf.Rect(72, 60 + 34 * i, 400, 84 + 34 * i)
                    page.add_widget(w)
                doc.save(src)
            entry = dict(id='sample-public-form', number='X-1', title='Sample', kind='form', who=['applicant'],
                         processes=[], urls=['https://example.org/x-1.pdf'], status='verified', filler=None)
            import autofill
            drafts = Path(tmp) / 'drafts'
            old = autofill.LIBRARY
            autofill.LIBRARY = Path(tmp)
            try:
                got = paperwork.blanks(Path(tmp) / 'blanks', entries=[entry],
                                       get=lambda url, dest: dest.write_bytes(src.read_bytes()))
            finally:
                autofill.LIBRARY = old
            self.assertIn('draft with 2 mapped boxes', got[0]['result'])
            spec = json.loads((drafts / 'sample-public-form.json').read_text())
            self.assertFalse(spec['reviewed'])
            with self.assertRaises(SystemExit):
                paperwork.blanks(paperwork.ROOT / 'tmp-blanks', entries=[entry])


class DhsRelease(unittest.TestCase):
    def test_filler_leaves_consents_signature_and_witness(self):
        import autofill
        spec = autofill.load('dhs-119-record-release')
        mapped = {f['widget'] for f in spec['fields']}
        self.assertTrue(spec['reviewed'])
        for box in ['Client Signature', 'Signature', 'Print name', 'Date', 'Date_2',
                    'maintains under my name to myself or my representative from']:
            self.assertNotIn(box, mapped)
        self.assertFalse([w for w in mapped if 'consent' in w.lower()])


if __name__ == '__main__':
    unittest.main()
