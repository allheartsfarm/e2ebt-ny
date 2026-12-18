import unittest
from ocr_sources import resolve
class SourcesTest(unittest.TestCase):
    def test_conflict(self):
        s=[{"source":"synthetic","facts":[{"key":"city","value":"A","reference":"1"},{"key":"city","value":"B","reference":"2"}]}]
        self.assertEqual(resolve(["city"],s)["city"]["status"],"conflict")
        self.assertFalse(resolve(["city"],s)["city"]["confirmed"])
    def test_missing(self):
        self.assertEqual(resolve(["city"],[])["city"]["status"],"missing")
