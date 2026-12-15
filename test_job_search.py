import hashlib
import unittest
from unittest.mock import patch

import fitz
import job_search as js


class JobSearchTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(date="2026-02-02", activity="Applied", employer="Example", minutes=None)
        self.data = dict(name="Test Applicant", case_number="0001", month="2026-02",
                         activities=[self.row])

    def test_estimates(self):
        self.assertEqual(js.duration({"minutes": [10, 25]}), ("Est. 10-25 min", 10))
        for value in ([20, 10], [False, 12], [2, 1500], [5]):
            with self.assertRaises(ValueError):
                js.duration({"minutes": value})

    def test_daily(self):
        self.data["daily_minutes"] = {"2026-02-02": [10, 30]}
        self.data["activities"] = [self.row, self.row.copy()]
        with fitz.open() as doc:
            for _ in range(4):
                doc.new_page(width=612, height=792)
            blank = doc.tobytes()
        with patch.object(js, "SHA", hashlib.sha256(blank).hexdigest()):
            pdf = js.render(self.data, blank)
        with fitz.open(stream=pdf, filetype="pdf") as doc:
            fields = {w.field_name: w.field_value for w in doc[1].widgets()}
            self.assertEqual(fields["row1_time"], "Day: Est. 10-30 min")
            self.assertEqual(fields["row2_time"], "In daily total")
        self.row["minutes"] = 5
        with self.assertRaises(ValueError):
            js.validate(self.data)

    def test_limits(self):
        for change in ({"minutes": True}, {"minutes": 0}, {"minutes": -4},
                       {"date": "2026-03-01"}, {"employer": ""}):
            with self.assertRaises(ValueError):
                js.validate(dict(self.data, activities=[self.row | change]))
        with self.assertRaises(ValueError):
            js.validate(dict(self.data, activities=[self.row]*39))
        with self.assertRaises(ValueError):
            js.render(self.data, b"unexpected revision")

    def test_fields_and_page_break(self):
        with fitz.open() as doc:
            for _ in range(4):
                doc.new_page(width=612, height=792)
            blank = doc.tobytes()
        self.data["activities"] = [self.row]*21 + [self.row | {"minutes": 25}]*17
        with patch.object(js, "SHA", hashlib.sha256(blank).hexdigest()):
            pdf = js.render(self.data, blank)
        with fitz.open(stream=pdf, filetype="pdf") as doc:
            fields = [{w.field_name: w.field_value for w in p.widgets()} for p in doc]
            self.assertEqual(fields[0]["case_number"], "0001")
            self.assertFalse(fields[1]["row21_time"])
            self.assertEqual(fields[2]["row22_time"], "25 min")
            self.assertEqual(fields[2]["row38_employer"], "Example")
            self.assertFalse(fields[2]["signed_date"])
            self.assertEqual(fields[3], {})
