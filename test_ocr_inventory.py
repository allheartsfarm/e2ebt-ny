import unittest
from ocr_inventory import merge
class InventoryTest(unittest.TestCase):
    def test_unmatched_preserved(self):
        data={"sha256":"test","pages":[{"page":1,"rotation":0,"bounds":[0,0,100,100],"candidates":[]}]}
        bundle={"sha256":"test","baseline":data,"evidence":{"FFDNet-L":[{"page":1,"rect":[10,10,20,20],"label":"test"}]}}
        result=merge(bundle)
        self.assertEqual(len(result["pages"][0]["candidates"]),1)
        self.assertEqual(len(data["pages"][0]["candidates"]),0)
        self.assertEqual(result["inventory_sha256"],merge(bundle)["inventory_sha256"])
