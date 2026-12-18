import unittest
from pathlib import Path
from ocr_workflow import compile_model,advance
class WorkflowTest(unittest.TestCase):
    def test_review_loop(self):
        m=compile_model(Path(__file__).with_name("ocr-pipeline.bpmn"))
        self.assertEqual(advance(m,"gate"),"review")
        self.assertEqual(advance(m,"gate","pass"),"answers")
        self.assertEqual(advance(m,"start"),"extract")
        self.assertIsNone(advance(m,"end"))
