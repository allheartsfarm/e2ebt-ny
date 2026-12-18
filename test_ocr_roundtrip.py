"""Synthetic PDF round-trip regression tests; no applicant data."""
import tempfile
import unittest
from pathlib import Path
import flatform as flat
from ocr_pipeline import digest
from ocr_draft import render

class RoundTripTest(unittest.TestCase):
    def test_native_text(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"blank.pdf"
            output=Path(d)/"draft.pdf"
            rect=[50,50,250,80]
            with flat.fitz.open() as doc:
                p=doc.new_page()
                w=flat.fitz.Widget()
                w.field_name="synthetic"
                w.field_type=flat.fitz.PDF_WIDGET_TYPE_TEXT
                w.rect=flat.fitz.Rect(rect)
                p.add_widget(w)
                doc.save(source)
            data={"sha256":digest(source)}
            edits=[{"page":1,"rect":rect,"kind":"widget","widget":"synthetic","answer_type":"text","value":"Example"}]
            render(source,data,edits,output)
            with flat.fitz.open(output) as doc:
                self.assertEqual(next(doc[0].widgets()).field_value,"Example")
            self.assertEqual(digest(source),data["sha256"])
    def test_reject_wrong_fingerprint(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"blank.pdf"
            source.write_bytes(b"synthetic")
            output=Path(d)/"draft.pdf"
            with self.assertRaises(ValueError):
                render(source,{"sha256":"wrong"},[],output)
            self.assertFalse(output.exists())

    def test_native_checkbox(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"blank.pdf"
            output=Path(d)/"draft.pdf"
            rect=[50,50,70,70]
            with flat.fitz.open() as doc:
                p=doc.new_page()
                w=flat.fitz.Widget()
                w.field_name="synthetic_choice"
                w.field_type=flat.fitz.PDF_WIDGET_TYPE_CHECKBOX
                w.rect=flat.fitz.Rect(rect)
                p.add_widget(w)
                doc.save(source)
            render(source,{"sha256":digest(source)},[{"page":1,"rect":rect,"kind":"widget","widget":"synthetic_choice","answer_type":"boolean","value":True}],output)
            with flat.fitz.open(output) as doc:
                p=doc[0]
                w=next(p.widgets())
                self.assertEqual(w.field_value,w.on_state())
    def test_flat_text(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"blank.pdf"
            output=Path(d)/"draft.pdf"
            rect=[50,50,250,80]
            with flat.fitz.open() as doc:
                doc.new_page()
                doc.save(source)
            render(source,{"sha256":digest(source)},[{"page":1,"rect":rect,"kind":"text","answer_type":"text","value":"Example"}],output)
            with flat.fitz.open(output) as doc:
                self.assertIn("Example",doc[0].get_text())
