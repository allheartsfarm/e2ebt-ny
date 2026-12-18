import unittest,tempfile
from pathlib import Path
from ocr_final import final_gate
from ocr_pipeline import digest
class FinalTest(unittest.TestCase):
    def test_pending_and_changed_draft(self):
        with tempfile.TemporaryDirectory() as d:
            s=Path(d)/"source"; s.write_bytes(b"source")
            f=Path(d)/"draft"; f.write_bytes(b"draft")
            a={"source_sha256":digest(s),"draft_sha256":digest(f),"visual_review":True,"reviewer":"synthetic"}
            self.assertTrue(final_gate(s,f,[],a)["complete"])
            self.assertFalse(final_gate(s,f,["missing"],a)["complete"])
            f.write_bytes(b"changed")
            self.assertFalse(final_gate(s,f,[],a)["complete"])

    def test_resume(self):
        from ocr_final import resume
        with tempfile.TemporaryDirectory() as d:
            s=Path(d)/"source"; s.write_bytes(b"source")
            f=Path(d)/"draft"; f.write_bytes(b"draft")
            report={"state":"visual","draft":True,"pending":[],"source_sha256":digest(s),"draft_sha256":digest(f)}
            approval={"source_sha256":digest(s),"draft_sha256":digest(f),"visual_review":True,"reviewer":"synthetic"}
            self.assertEqual(resume(s,f,report,approval)["state"],"end")
            report["pending"]=["manual"]
            self.assertEqual(resume(s,f,report,approval)["state"],"visual")
