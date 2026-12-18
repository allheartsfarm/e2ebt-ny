import unittest
from ocr_pipeline import audit

class AuditTest(unittest.TestCase):
    def test_unreviewed_fails(self):
        self.assertFalse(audit({"sha256":"x","pages":[{"page":1,"candidates":[]}]},{"sha256":"x"})["ready_for_answer_review"])
    def test_missing_candidate_fails(self):
        self.assertFalse(audit({"sha256":"x","pages":[{"page":1,"candidates":[{"id":"p1-1"}]}]},
            {"sha256":"x","pages":{"1":{"visual_review":True,"reviewer":"synthetic","unresolved_regions":[]}}})["ready_for_answer_review"])
    def test_reviewed_passes(self):
        self.assertTrue(audit({"sha256":"x","pages":[{"page":1,"candidates":[{"id":"p1-1"}]}]},
            {"sha256":"x","pages":{"1":{"visual_review":True,"reviewer":"synthetic","unresolved_regions":[],"decisions":{"p1-1":{"status":"manual","reason":"signature"}}}}})["ready_for_answer_review"])
