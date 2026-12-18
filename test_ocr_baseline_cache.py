"""Concurrent baseline extraction regression with a synthetic PDF."""
import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import flatform as flat
from ocr_pipeline import extract

class BaselineCacheTest(unittest.TestCase):
    def test_concurrent_requests_share_scan(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            pdf=root/"blank.pdf"
            with flat.fitz.open() as doc:
                p=doc.new_page()
                p.insert_text((50,50),"Synthetic text for testing cached document extraction.")
                doc.save(pdf)
            with patch("ocr_pipeline.flat.vector_shapes",wraps=flat.vector_shapes) as scan:
                with ThreadPoolExecutor(max_workers=4) as pool:
                    results=list(pool.map(lambda _:extract(pdf,root/"cache"),range(8)))
                self.assertEqual(scan.call_count,1)
            self.assertTrue(all(x==results[0] for x in results))
            self.assertEqual(len(list((root/"cache").glob("*.json"))),1)
