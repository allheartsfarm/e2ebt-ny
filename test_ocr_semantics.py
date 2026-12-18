import unittest
from ocr_semantics import hints,choice_groups
class SemanticTest(unittest.TestCase):
    def test_protected(self):
        self.assertTrue(hints({"label":"Applicant signature"})["protected"])
    def test_ambiguous(self):
        self.assertTrue(hints({"label":"First name / Last name"})["ambiguous"])
    def test_group(self):
        self.assertEqual(len(choice_groups({"candidates":[{"id":"a","kind":"choice","rect":[0,0,8,8]},{"id":"b","kind":"choice","rect":[20,0,28,8]}]})),1)
