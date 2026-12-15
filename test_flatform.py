import json
import tempfile
import unittest
from pathlib import Path

import pymupdf

import autofill
import flatform


def flat_form(path):
    with pymupdf.open() as doc:
        page = doc.new_page()
        y = 60
        page.insert_text((50, y), "Form EX-1 Daily activities report for testing the flat form reader", fontsize=10)
        page.insert_text((50, y + 30), "1. Describe what you do from the time you wake up until going to bed.", fontsize=10)
        page.draw_line((40, y + 100), (570, y + 100))
        page.insert_text((50, y + 120), "2. Do you take care of pets or other animals?", fontsize=10)
        page.draw_rect(pymupdf.Rect(400, y + 111, 410, y + 121))
        page.insert_text((414, y + 120), "Yes", fontsize=10)
        page.draw_rect(pymupdf.Rect(460, y + 111, 470, y + 121))
        page.insert_text((474, y + 120), "No", fontsize=10)
        page.insert_text((60, y + 140), 'If "YES," what do you do for them?', fontsize=10)
        page.draw_line((40, y + 180), (570, y + 180))
        page.insert_text((50, y + 200), "City", fontsize=10)
        page.draw_line((90, y + 200), (300, y + 200))
        page.insert_text((50, y + 240), "Signature of person completing this form", fontsize=10)
        page.draw_line((260, y + 240), (500, y + 240))
        page.insert_text((50, y + 300), "This page intentionally has a footer line with more words in it.", fontsize=8)
        doc.save(path)


class FlatFormTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.blank = self.dir / "flat.pdf"
        flat_form(self.blank)

    def test_detect_spaces_and_needs(self):
        spec = flatform.detect(self.blank, "ex-1", preview=self.dir / "preview.pdf")
        labels = {f["label"]: f for f in spec["fields"]}
        describe = next(f for f in spec["fields"] if f["label"].startswith("1. Describe"))
        self.assertEqual((describe["kind"], describe["need"]), ("text", "required"))
        self.assertGreater(describe["rect"][3] - describe["rect"][1], 30)
        checks = [f for f in spec["fields"] if f["kind"] == "check"]
        self.assertEqual(sorted(f["label"].split(" — ")[-1] for f in checks), ["No", "Yes"])
        follow = next(f for f in spec["fields"] if f["label"].startswith('If "YES,"'))
        self.assertEqual(follow["need"], "conditional")
        self.assertIn("City", labels)
        sign = next(f for f in spec["fields"] if "Signature" in f["label"])
        self.assertEqual(sign["need"], "never")
        self.assertTrue((self.dir / "preview.pdf").exists())

    def test_fill_defaults_and_never_signs(self):
        spec = flatform.detect(self.blank, "ex-1")
        spec["reviewed"] = True
        spec["default"] = "Don't know"
        describe = next(f for f in spec["fields"] if f["label"].startswith("1. Describe"))
        yes = next(f for f in spec["fields"] if f["label"].endswith("Yes"))
        city = next(f for f in spec["fields"] if f["label"] == "City")
        city["shared"] = "city"
        answers = {describe["key"]: "I wake up in my car and look for somewhere warm. " * 6, yes["key"]: True}
        out = self.dir / "out.pdf"
        report = flatform.fill(spec, self.blank, answers, out, profile={"city": "Exampleton"})
        text = pymupdf.open(out)[0].get_text()
        self.assertIn("somewhere warm", text)
        self.assertIn("Exampleton", text)
        self.assertNotIn("Don't know", text.split("If")[1].split("City")[0])  # conditional stays blank
        self.assertTrue(report["manual"])
        sign = next(f for f in spec["fields"] if f["need"] == "never")
        with self.assertRaises(ValueError):
            flatform.fill(spec, self.blank, {sign["key"]: "Example"}, out)
        self.assertIn("## Left blank because they only apply sometimes", flatform.checklist(report))

    def test_saved_flat_fillers_are_clean(self):
        for path in autofill.LIBRARY.glob("*.json"):
            spec = json.loads(path.read_text())
            if not spec["blank"].get("flat"):
                continue
            for f in spec["fields"]:
                self.assertIn(f["need"], ("required", "conditional", "never"))
                self.assertNotRegex(f["label"], r"\b\d{3}-\d{2}-\d{4}\b|RQID|Case ID")


if __name__ == "__main__":
    unittest.main()
