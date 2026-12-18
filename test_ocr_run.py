import unittest
from unittest.mock import patch
from ocr_run import run

class RunTest(unittest.TestCase):
    @patch("ocr_run.extract",return_value={"sha256":"synthetic","pages":[]})
    def test_waits_for_review(self,extract):
        self.assertEqual(run("blank","cache")["state"],"review")
    @patch("ocr_run.extract",return_value={"sha256":"synthetic","pages":[{"page":1,"candidates":[]}]})
    def test_failed_audit_returns_to_review(self,extract):
        self.assertEqual(run("blank","cache",{"sha256":"synthetic"})["state"],"review")
