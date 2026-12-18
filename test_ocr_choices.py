import unittest
from ocr_choices import validate_groups
class ChoiceTest(unittest.TestCase):
    def test_exclusive_conflict(self):
        data={"pages":[{"page":1}]}
        decisions={k:{"status":"mapped","answer_type":"boolean","key":k} for k in ("a","b")}
        review={"pages":{"1":{"decisions":decisions,"choice_groups":[{"candidates":["a","b"],"exclusive":True,"reason":"synthetic"}]}}}
        answers={k:{"confirmed":True,"value":True} for k in ("a","b")}
        self.assertTrue(validate_groups(data,review,answers))
        self.assertFalse(validate_groups(data,review))
