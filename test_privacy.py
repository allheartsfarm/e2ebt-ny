import unittest

import privacy_check as pc


class PrivacyCheckTest(unittest.TestCase):
    def test_repository_is_clean(self):
        self.assertEqual(pc.main(), 0)

    def test_flags_personal_email_but_not_agency_or_example(self):
        self.assertTrue(pc.problems('a.md', 'write to someone@gmail.com'))
        self.assertFalse(pc.problems('a.md', 'SPOA@health.nyc.gov or a@example.org'))

    def test_flags_ssn_but_not_test_values_or_urls(self):
        self.assertTrue(pc.problems('a.md', 'SSN 212-55-1234'))
        self.assertFalse(pc.problems('a.md', 'use 000-00-1234 or 123-45-6789'))
        self.assertFalse(pc.problems('a.md', 'https://x.gov/Leasing%207-15-2024.pdf'))

    def test_flags_keys_attachments_and_denylist(self):
        self.assertTrue(pc.problems('a.js', 'const k = "sk-' + 'a' * 30 + '"'))
        self.assertTrue(pc.problems('library/blank.pdf', ''))
        self.assertTrue(pc.problems('a.md', 'Case for Jane Q Example', deny=['jane q example']))


if __name__ == '__main__':
    unittest.main()
