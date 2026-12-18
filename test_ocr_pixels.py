import tempfile
import unittest
from pathlib import Path
import flatform as flat
from ocr_pixels import verify_pixels
class PixelTest(unittest.TestCase):
    def test_detects_unapproved_change(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/"a.pdf",Path(d)/"b.pdf"
            with flat.fitz.open() as doc:
                doc.new_page()
                doc.save(a)
                doc[0].draw_rect(flat.fitz.Rect(20,20,40,40),fill=(0,0,0))
                doc.save(b)
            self.assertFalse(verify_pixels(a,b,[])["passed"])
            self.assertTrue(verify_pixels(a,b,[{"page":1,"rect":[18,18,42,42]}])["passed"])
