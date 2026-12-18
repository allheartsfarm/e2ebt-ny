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

    def test_real_workflow(self):
        import tempfile
        from pathlib import Path
        import flatform as flat
        from ocr_pipeline import extract
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            pdf=root/"blank.pdf"
            cache=root/"cache"
            output=root/"draft.pdf"
            with flat.fitz.open() as doc:
                p=doc.new_page()
                p.insert_text((50,30),"Synthetic application form for regression testing")
                w=flat.fitz.Widget()
                w.field_name="example"
                w.field_type=flat.fitz.PDF_WIDGET_TYPE_TEXT
                w.rect=flat.fitz.Rect(50,50,250,80)
                p.add_widget(w)
                doc.save(pdf)
            data=extract(pdf,cache)
            decisions={}
            for c in data["pages"][0]["candidates"]:
                decisions[c["id"]]=({"status":"mapped","key":"example","role":"applicant","answer_type":"text","reason":"synthetic widget"} if c["kind"]=="widget" else {"status":"not_field","reason":"synthetic fixture has one field"})
            review={"sha256":data["sha256"],"pages":{"1":{"visual_review":True,"reviewer":"synthetic fixture","unresolved_regions":[],"decisions":decisions}}}
            self.assertEqual(run(pdf,cache,review)["state"],"answers")
            result=run(pdf,cache,review,{"example":{"confirmed":True,"source":"synthetic","value":"Example"}},output)
            self.assertEqual(result["state"],"visual")
            self.assertEqual(result["applied"],1)
            self.assertEqual(result["pending"],[])
            with flat.fitz.open(output) as doc:
                p=doc[0]
                self.assertEqual(next(p.widgets()).field_value,"Example")
