import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location("survivor_compiler",Path(__file__).with_name("compile.py"))
C=importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

class ModelTests(unittest.TestCase):
    def setUp(self):
        self.model=C.compile_model()
    def test_routes(self):
        self.assertTrue({"journey","evidence","msp_intake","protection","compensation","referrals","monitor"} <= self.model["processes"].keys())
    def test_question_types(self):
        qs=C.questions(self.model,"protection","pr_route")
        self.assertEqual({q["requirement"] for q in qs},{"required","optional","conditional"})
    def test_safety_policy(self):
        p=self.model["policy"]
        self.assertEqual(p["permissions"],"deny_by_default")
        self.assertEqual(p["submission"],"human_only")
        self.assertEqual(p["noAutomaticPoliceContact"],"true")
        self.assertEqual(p["schedule"],"explicit_opt_in")
    def test_send_gates(self):
        for p in self.model["processes"].values():
            for key,n in p["nodes"].items():
                if n.get("action")=="send_approved":
                    prev=[p["nodes"][f["sourceRef"]] for f in p["flows"] if f["targetRef"]==key]
                    self.assertTrue(prev and all(x.get("approval")=="recipient_payload_channel" for x in prev),key)
    def test_waits_have_timer(self):
        for p in self.model["processes"].values():
            for key,n in p["nodes"].items():
                if n["kind"]=="eventBasedGateway":
                    successors=[p["nodes"][f["targetRef"]] for f in p["flows"] if f["sourceRef"]==key]
                    self.assertTrue(any(s["duration"]=="P1D" for s in successors),key)
if __name__=="__main__":
    unittest.main()
