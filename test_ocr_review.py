import unittest
from ocr_review import review_template
from ocr_pipeline import audit
from ocr_draft import plan

class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.data={"sha256":"synthetic","pages":[{"page":1,"candidates":[
            {"id":"p1-1","label":"Name","rect":[10,10,100,25],"kind":"text"}]}]}
        self.review=review_template(self.data)
    def test_template_fails_closed(self):
        self.assertFalse(audit(self.data,self.review)["ready_for_answer_review"])
    def test_confirmed_source_required(self):
        p=self.review["pages"]["1"]
        p.update(visual_review=True,reviewer="synthetic",unresolved_regions=[])
        p["decisions"]["p1-1"].update(status="mapped",reason="synthetic",
            key="name",role="applicant",answer_type="text")
        self.assertEqual(plan(self.data,self.review,{}),([],["p1-1"]))
        edits,pending=plan(self.data,self.review,{"name":{"value":"Example Person","source":"synthetic","confirmed":True}})
        self.assertEqual(len(edits),1)
        self.assertEqual(pending,[])
