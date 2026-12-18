import unittest
from types import SimpleNamespace
from ocr_draft import widget_matches
class WidgetTest(unittest.TestCase):
    def test_checkbox_export_values(self):
        w=SimpleNamespace(field_type_string="CheckBox",field_value="CustomYes")
        self.assertTrue(widget_matches(w,{"answer_type":"boolean","value":True}))
        w.field_value="Off"
        self.assertTrue(widget_matches(w,{"answer_type":"boolean","value":False}))
        self.assertFalse(widget_matches(w,{"answer_type":"boolean","value":True}))
