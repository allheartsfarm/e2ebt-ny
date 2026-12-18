import unittest
from ocr_manual import unresolved
class ManualTest(unittest.TestCase):
    def test_resolution(self):
        report={"pending":["p1-1","p1-2"],"source_sha256":"s","draft_sha256":"d"}
        r={"field_id":"p1-1","source_sha256":"s","draft_sha256":"d","status":"not_applicable","reviewer":"synthetic","reason":"conditional section","evidence":"review note"}
        self.assertEqual(unresolved(report,[r]),["p1-2"])
        with self.assertRaises(ValueError):
            unresolved(report,[dict(r,draft_sha256="changed")])
        with self.assertRaises(ValueError):
            unresolved(report,[dict(r,status="signed")])
        with self.assertRaises(ValueError):
            unresolved(report,[r,r])
