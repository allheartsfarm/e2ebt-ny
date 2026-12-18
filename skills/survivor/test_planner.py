import importlib.util
from pathlib import Path
import unittest
s=importlib.util.spec_from_file_location("survivor_planner",Path(__file__).with_name("planner.py"))
P=importlib.util.module_from_spec(s);s.loader.exec_module(P)
class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.m=P._compiler.compile_model()
        self.safe=dict(identity_verified=True,consent_current=True,channel_safe=True)
    def test_denied(self):
        self.assertEqual(P.question_plan(self.m,"protection","pr_route",{})["state"],"blocked_consent")
        self.assertEqual(P.daily_plan(self.m,dict(self.safe,scheduled=True))["state"],"blocked_consent")
    def test_questions(self):
        r=P.question_plan(self.m,"protection","pr_route",dict(self.safe,conditions={"family_offense_path":True},facts={"legal.route":{"confirmed":True,"fresh":True,"source":"synthetic","value":"self-help"}}))
        self.assertEqual({q["key"] for q in r["questions"]},{"legal.relationship","legal.address_confidential"})
        self.assertTrue(all(q["blocking"] for q in r["questions"]))
    def test_unknown_condition(self):
        r=P.question_plan(self.m,"protection","pr_route",self.safe)
        self.assertIn("legal.relationship",{q["key"] for q in r["unknown_conditions"]})
    def test_daily(self):
        r=P.daily_plan(self.m,dict(self.safe,today="2026-01-02",active=[{"instance":"synthetic","process":"protection","node":"pr_review","status":"blocked","due":"2026-01-01"}]))
        self.assertTrue(r["tasks"][0]["overdue"])
        self.assertTrue(r["tasks"][0]["help_needed"])
        self.assertEqual(r["tasks"][0]["role"],"survivor")
    def test_schedule_model(self):
        self.assertIn("mo_daily_start",self.m["processes"]["monitor"]["nodes"])
if __name__=="__main__":
    unittest.main()
