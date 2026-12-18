import importlib.util
from pathlib import Path
import tempfile,unittest
from cryptography.fernet import Fernet
def load(name):
    s=importlib.util.spec_from_file_location(name,Path(__file__).with_name(name+".py"));m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
R=load("runtime");S=load("private_store");A=load("adapters");V=load("svg");O=load("ocr_bridge")
class Integration(unittest.TestCase):
    def setUp(self):
        self.m=R.C.compile_model();self.scope=dict(case="synthetic",identity_verified=True,consent_current=True,channel_safe=True)
    def test_scope_and_replay(self):
        st=R.start(self.m,"journey","synthetic","i")
        event=dict(case="synthetic",instance="i",revision=0,id="e",kind="complete",at="2026-01-01T00:00:00Z")
        with self.assertRaises(ValueError): R.advance(self.m,st,event,{})
        next=R.advance(self.m,st,event,self.scope);self.assertEqual(next["node"],"consent")
        with self.assertRaises(ValueError): R.advance(self.m,next,event,self.scope)
    def test_store(self):
        with tempfile.TemporaryDirectory() as d:
            s=S.Store(d,Fernet.generate_key());v={"case":"synthetic","revision":0,"note":"synthetic secret"}
            s.save("synthetic",v,None);self.assertEqual(s.load("synthetic"),v)
            self.assertNotIn(b"synthetic secret",s.path("synthetic").read_bytes())
            with self.assertRaises(ValueError):s.save("synthetic",v,None)
    def test_connector(self):
        scope=dict(self.scope,sources={"gmail":["approved-thread"]})
        r=A.retrieve("synthetic",scope,[{"source":"gmail","selector":"approved-thread"},{"source":"google_drive","selector":"anything"}],{"gmail":lambda _: [{"reference":"fake","observed_at":"2026-01-01","content":"synthetic"}]})
        self.assertEqual(len(r["records"]),1);self.assertFalse(r["records"][0]["confirmed"]);self.assertEqual(r["blockers"][0]["reason"],"not_authorized")
    def test_forms_and_svg(self):
        self.assertEqual(len(self.m["forms"]),4)
        import xml.etree.ElementTree as E
        for p in self.m["processes"].values(): E.fromstring(V.render(p))
        r=O.prepare("NY_OVS_CRIME_VERIFICATION",None,None,dict(self.scope,forms=["NY_OVS_CRIME_VERIFICATION"]))
        self.assertEqual(r["state"],"provider_required")
