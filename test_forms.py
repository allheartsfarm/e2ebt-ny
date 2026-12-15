import json
import tempfile
import unittest
from pathlib import Path
import fitz
import forms
import documents


class PacketTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.case = Path(temp.name)
        self.inputs = self.case/"input"
        self.inputs.mkdir()
        forms.answer(self.case,dict(key="name",value="Example Person",source="test",status="confirmed"))

    def test_widget(self):
        with fitz.open() as doc:
            pg = doc.new_page()
            for y, name in enumerate(["Applicant Name","Provider Name","Signature"]):
                w = fitz.Widget()
                w.field_name = name
                w.field_type = fitz.PDF_WIDGET_TYPE_TEXT
                w.rect = fitz.Rect(100,100+40*y,350,125+40*y)
                pg.add_widget(w)
            doc.save(self.inputs/"test.pdf")
        review = forms.discover_inputs(self.case)
        specs = forms.read(review/"candidates.json",[])
        self.assertEqual(len(specs[0]["fields"]),1)
        with self.assertRaises(ValueError):
            forms.fill(self.case,specs[0],forms.profile(self.case),self.case/"bad.pdf")
        key = specs[0]["id"]
        forms.approve(self.case,review.name,[key])
        dest = forms.build(self.case)
        self.assertTrue((dest/(key+".pdf")).exists(),(dest/"review.json").read_text())
        with fitz.open(dest/(key+".pdf")) as d:
            self.assertIn("Example Person",d[0].get_text())
        (self.inputs/"test.pdf").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            forms.approve(self.case,review.name,[key])

    def test_print_and_scan(self):
        for scanned in [False,True]:
            with fitz.open() as doc:
                pg = doc.new_page()
                pg.insert_text((40,70),"FIA-1021w Medical Statement",fontsize=14)
                pg.insert_text((40,110),"Client/Patient Name:",fontsize=13)
                if scanned:
                    pix=pg.get_pixmap(matrix=fitz.Matrix(2,2))
                    doc.delete_page(0)
                    pg=doc.new_page()
                    pg.insert_image(pg.rect,pixmap=pix)
                doc.save(self.inputs/(str(scanned)+".pdf"))
        review=forms.discover_inputs(self.case)
        specs=forms.read(review/"candidates.json",[])
        self.assertEqual(len(specs),2)
        for spec in specs:
            self.assertEqual([field["key"] for field in spec["fields"]],["name"],spec)
            forms.approve(self.case,review.name,[spec["id"]])
        out=forms.build(self.case)
        self.assertTrue(all('filled' in entry for entry in forms.read(out/"review.json",[])))

    def test_letters(self):
        out=documents.generate(self.case,forms.profile(self.case),[])
        self.assertEqual(len(list(out.glob("*.pdf"))),5)
        for path in out.glob("*.pdf"):
            with fitz.open(path) as doc:
                self.assertIn("Example Person",doc[0].get_text())
                self.assertTrue(doc[0].get_pixmap().width)
        forms.answer(self.case,dict(key="name",status="withdrawn",source="test"))
        self.assertNotIn("name",forms.profile(self.case))


if __name__=="__main__":
    unittest.main()
