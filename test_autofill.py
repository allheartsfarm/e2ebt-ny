import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

import pymupdf

import autofill
import forms
import gather


def make_form(path, fields, combo=None):
    with pymupdf.open() as doc:
        page = doc.new_page()
        for i, (name, kind) in enumerate(fields):
            w = pymupdf.Widget()
            w.field_name = name
            w.field_label = name
            w.field_type = kind
            w.rect = pymupdf.Rect(72, 60 + 34 * i, 400, 84 + 34 * i)
            if kind == pymupdf.PDF_WIDGET_TYPE_COMBOBOX:
                w.choice_values = combo
                w.field_value = " "
            page.add_widget(w)
        doc.save(path)


TEXT, SIG, COMBO = pymupdf.PDF_WIDGET_TYPE_TEXT, pymupdf.PDF_WIDGET_TYPE_SIGNATURE, pymupdf.PDF_WIDGET_TYPE_COMBOBOX


class AutofillTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.blank = self.dir / "blank.pdf"
        make_form(self.blank, [("First Name", TEXT), ("Last Name", TEXT), ("Date of Birth", TEXT),
                               ("SSN", TEXT), ("Signature", SIG), ("Provider Name", TEXT),
                               ("Initials", TEXT), ("Name", TEXT), ("Phone", TEXT), ("Phone_2", TEXT),
                               ("Borough", COMBO)],
                  combo=[" ", "Kings County (Brooklyn)", "New York County (Manhattan)"])
        self.answers = {"first_name": "Example", "last_name": "Person", "dob": "1990-01-02",
                        "ssn": "000-00-1234", "phone": "555-0100", "borough": "Brooklyn"}

    def spec(self):
        spec = autofill.learn(self.blank, "test-form", "Test form")
        spec["reviewed"] = True
        return spec

    def test_learn_maps_applicant_and_protects_the_rest(self):
        spec = autofill.learn(self.blank, "test-form")
        keys = [f["key"] for f in spec["fields"]]
        self.assertEqual(keys, ["first_name", "last_name", "dob", "ssn", "phone", "borough"])
        manual = {m["name"] for m in spec["manual"]}
        self.assertEqual(manual, {"Signature", "Provider Name", "Initials"})
        unmapped = {u["name"] for u in spec["unmapped"]}
        self.assertIn("Name", unmapped)      # a bare "Name" may be someone else's
        self.assertIn("Phone_2", unmapped)   # repeated key goes to review
        self.assertFalse(spec["reviewed"])
        self.assertNotIn("Example", json.dumps(spec))

    def test_fill_masks_and_holds_sensitive(self):
        out = self.dir / "draft.pdf"
        report = autofill.fill(self.spec(), self.blank, self.answers, out)
        self.assertIn("ssn", report["held"])
        values = {w.field_name: w.field_value for p in pymupdf.open(out) for w in p.widgets()}
        self.assertEqual(values["First Name"], "Example")
        self.assertEqual(values["Date of Birth"], "01/02/1990")
        self.assertEqual(values["Borough"], "Kings County (Brooklyn)")
        self.assertFalse(values["SSN"])
        self.assertFalse(values["Signature"] if "Signature" in values else "")
        report = autofill.fill(self.spec(), self.blank, self.answers, out, allow=["ssn"])
        self.assertIn({"key": "ssn", "value": "*****1234"}, report["filled"])
        self.assertNotIn("000-00-1234", autofill.checklist(report))

    def test_refuses_unreviewed_changed_or_protected(self):
        with self.assertRaises(ValueError):
            autofill.fill(autofill.learn(self.blank, "x"), self.blank, self.answers, self.dir / "a.pdf")
        other = self.dir / "other.pdf"
        make_form(other, [("First Name", TEXT)])
        with self.assertRaises(ValueError):
            autofill.fill(self.spec(), other, self.answers, self.dir / "b.pdf")
        spec = self.spec()
        spec["fields"].append({"page": 1, "widget": "Provider Name", "key": "full_name"})
        with self.assertRaises(ValueError):
            autofill.fill(spec, self.blank, self.answers, self.dir / "c.pdf")

    def test_new_edition_matches_by_label(self):
        spec = {"id": "pub", "title": "Public", "blank": {"sha256": None}, "reviewed": True,
                "expect": ["first_name", "dob"], "fields": [], "manual": []}
        with self.assertRaises(ValueError):
            autofill.fill(spec, self.blank, self.answers, self.dir / "d.pdf")
        report = autofill.fill(spec, self.blank, self.answers, self.dir / "d.pdf", require_review=False)
        self.assertEqual([f["key"] for f in report["filled"]], ["first_name", "dob"])
        self.assertIn("warning", report)

    def test_named_boxes_survive_long_tooltips(self):
        blank = self.dir / "agency.pdf"
        with pymupdf.open() as doc:
            page = doc.new_page()
            for i, (name, tip) in enumerate([("Name", "Authorization to disclose ... NAME (First, Middle, Last)"),
                                             ("Witness1", "Witness signature")]):
                w = pymupdf.Widget()
                w.field_name, w.field_label, w.field_type = name, tip, TEXT
                w.rect = pymupdf.Rect(72, 60 + 40 * i, 400, 84 + 40 * i)
                page.add_widget(w)
            doc.save(blank)
        spec = {"id": "agency", "title": "Agency", "blank": {"sha256": None}, "reviewed": True,
                "expect": ["full_name", "dob"], "byName": {"Witness1": "full_name"},
                "fields": [], "manual": []}
        # A named box is still skipped when its own name is protected.
        report = autofill.fill(spec, blank, self.answers, self.dir / "e.pdf", require_review=False)
        self.assertEqual(report["filled"], [])
        spec["byName"] = {"Name": "full_name"}
        report = autofill.fill(spec, blank, self.answers, self.dir / "e.pdf", require_review=False)
        self.assertEqual([f["key"] for f in report["filled"]], ["full_name"])
        self.assertEqual(report["notFound"], ["dob"])

    def test_inbox_drafts_new_forms_once(self):
        inbox = self.dir / "inbox"
        inbox.mkdir()
        (inbox / "Referral Form.pdf").write_bytes(self.blank.read_bytes())
        lib = self.dir / "library"
        old = autofill.LIBRARY
        autofill.LIBRARY = lib
        try:
            first = autofill.inbox(inbox, write=True)
            self.assertEqual(first[0]["status"], "new")
            self.assertTrue((lib / "drafts" / (first[0]["filler"].split("/")[1] + ".json")).exists())
            self.assertEqual(autofill.inbox(inbox)[0]["status"], "known")
        finally:
            autofill.LIBRARY = old

    def test_saved_library_is_clean(self):
        for path in autofill.LIBRARY.glob("*.json"):
            spec = json.loads(path.read_text())
            self.assertTrue(autofill.ID.fullmatch(spec["id"]), path)
            if spec["blank"].get("flat"):
                continue  # checked in test_flatform
            for field in spec["fields"]:
                self.assertIn(field["key"], set(autofill.KEYS["keys"]) | set(spec.get("custom", {})), path)
                self.assertNotRegex(field["widget"], autofill.PROTECTED.pattern)
            self.assertEqual(spec.get("prefilledInBlank", []), [], path)


class GatherTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.case = Path(temp.name)

    def test_proposals_need_confirmation(self):
        gather.from_facts(self.case, {"phone": {"value": "555-0100", "source": "sent mail signature"},
                                      "ssn": {"value": "000-00-1234", "source": "applicant"}})
        self.assertEqual(forms.profile(self.case), {})
        shown = {p["key"]: p["value"] for p in gather.pending(self.case)}
        self.assertEqual(shown["ssn"], "*****1234")
        gather.confirm(self.case, ["phone"])
        self.assertEqual(forms.profile(self.case), {"phone": "555-0100"})
        with self.assertRaises(ValueError):
            gather.from_facts(self.case, {"email": {"value": "a@example.org"}})

    def test_chase_income_and_mail(self):
        csv_path = self.case / "chase.csv"
        csv_path.write_text("Details,Posting Date,Description,Amount,Type,Balance\n"
                            "CREDIT,12/01/2026,EXAMPLE CAFE PAYROLL PPD ID: 123,600.00,ACH_CREDIT,1\n"
                            "CREDIT,11/15/2026,EXAMPLE CAFE PAYROLL PPD ID: 123,600.00,ACH_CREDIT,1\n"
                            "CREDIT,11/20/2026,ONLINE TRANSFER FROM CHK 1234,50.00,ACCT_XFER,1\n"
                            "DEBIT,11/21/2026,GROCERY,-20.00,DEBIT_CARD,1\n")
        gather.from_chase(self.case, csv_path, today=date(2026, 12, 14))
        text = next(p["value"] for p in gather.pending(self.case) if p["key"] == "income_sources")
        self.assertIn("Example Cafe Payroll", text)
        self.assertNotIn("Transfer", text)
        mail = self.case / "mail"
        mail.mkdir()
        (mail / "notice.txt").write_text("Your CIN: AB12345C and case number 12345678A")
        gather.from_mail(self.case, mail)
        keys = {p["key"]: p["value"] for p in gather.pending(self.case)}
        self.assertEqual(keys["cin"], "****345C")
        self.assertIn("hra_case", keys)


if __name__ == "__main__":
    unittest.main()
