import tempfile
from pathlib import Path
import unittest
import pymupdf as fitz
from ocr_pipeline import extract
from ocr_draft import render
import ocr_printed

class PrintedTests(unittest.TestCase):
    def test_underline_discovery_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); pdf=root/"blank.pdf";out=root/"draft.pdf"
            with fitz.open() as doc:
                p=doc.new_page()
                p.insert_text((40,40),"Synthetic printed form with more than fifteen readable words for reliable native text extraction.")
                p.insert_text((40,75),"Example name: _________________________________")
                doc.save(pdf)
            data=extract(pdf,root/"cache")
            fields=[x for x in data["pages"][0]["candidates"] if x["kind"]=="printed_line"]
            self.assertEqual(len(fields),1)
            self.assertEqual(data["version"],3)
            self.assertEqual(data,extract(pdf,root/"cache"))
            edit=dict(fields[0],page=1,value="Synthetic",answer_type="text")
            render(pdf,data,[edit],out)
            with fitz.open(out) as doc: self.assertIn("Synthetic",doc[0].get_text())
    def test_formatted_mask_discovered_not_written(self):
        with fitz.open() as doc:
            p=doc.new_page();p.insert_text((50,80),"Date: ____/____/________")
            result=ocr_printed.detect(p,p.get_text("words"))
            self.assertEqual(result[0]["kind"],"printed_mask")
            with self.assertRaises(ValueError):ocr_printed.write(p,dict(result[0],value="01/01/2000",answer_type="text"))
