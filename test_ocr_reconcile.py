import unittest
from ocr_reconcile import reconcile,benchmark
class ReconcileTest(unittest.TestCase):
    def test_duplicate_and_unmatched(self):
        a={"page":1,"rect":[0,0,10,10],"kind":"text"}
        b={"page":1,"rect":[20,0,30,10],"kind":"choice"}
        self.assertEqual(len(reconcile([a,a,b])),2)
        self.assertEqual(benchmark([a,a],[a,b])["fn"],1)
        self.assertEqual(benchmark([a,a],[a,b])["fp"],1)
    def test_conflict_retained(self):
        a={"page":1,"rect":[0,0,10,10],"kind":"text"}
        self.assertTrue(reconcile([a,dict(a,kind="choice")])[0]["kind_conflict"])
