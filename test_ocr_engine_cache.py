import tempfile
import unittest
from ocr_engine_cache import cached
class CacheTest(unittest.TestCase):
    def test_reuses_same_revision(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(cached(d,"a","engine","v1",lambda:[1]),[1])
            self.assertEqual(cached(d,"a","engine","v1",lambda:[2]),[1])
            self.assertEqual(cached(d,"a","engine","v2",lambda:[2]),[2])
