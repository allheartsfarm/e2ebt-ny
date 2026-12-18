import unittest
from ocr_dependencies import validate_dependencies
class DependencyTest(unittest.TestCase):
    def test_cycle(self):
        review={"pages":{"1":{"decisions":{"a":{"status":"mapped","key":"a","condition":{"key":"b","equals":True}},"b":{"status":"mapped","key":"b","condition":{"key":"a","equals":True}}}}}}
        self.assertTrue(validate_dependencies(review))
