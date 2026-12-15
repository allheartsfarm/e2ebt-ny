import tempfile
import unittest
from pathlib import Path
import fitz
from notice import extract


class NoticeTest(unittest.TestCase):
    def test_extract(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "notice.pdf"
            with fitz.open() as doc:
                doc.new_page().insert_text((25, 40), "Proof required by date shown on separate page. Ref 123456789")
                doc.new_page()
                doc.save(path)
            first, second = list(extract(path))
            self.assertIn("Proof required", first["candidate"])
            self.assertNotIn("123456789", first["candidate"])
            self.assertEqual(second["page"], 2)
            self.assertIn("review", second)
