import unittest,os,pathlib
from r4_r5_consumption import PINS,SCOPE,catalog,decide
class ConsumptionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d=pathlib.Path(os.environ["R4_EVIDENCE_DIR"])
        cls.raw={p:(d/p).read_bytes() for p in PINS}
        cls.rows=list(catalog(cls.raw).values())
    def req(self,e):
        return dict(consumer=e["consumers"][0],route=e["route"],source_sha256=e["source_sha256"],input_pcm_sha256=e["input_pcm_sha256"],candidate_pcm_sha256=e["candidate_pcm_sha256"],scope=SCOPE,rights_receipt_sha256="a"*64)
    def test_all_evidence_rows(self):
        got=[]
        for e in self.rows:
            q=decide(self.raw,self.req(e),authorize=lambda *x:True,verify_artifact=lambda x:True)
            self.assertFalse(q["execution_authority"]);self.assertFalse(q["publication"]);self.assertFalse(q["r5_activation"])
            got.append(q["state"])
        self.assertEqual(got.count("EVALUATION_ONLY"),11)
        for s in ("QUALITY_FAIL","INHERITED_ABSTENTION","BLOCKED_UPSTREAM_CONTOUR"):self.assertEqual(got.count(s),1)
    def test_default_and_deny(self):
        e=next(x for x in self.rows if x["state"]=="CANDIDATE");r=self.req(e)
        self.assertEqual(decide(self.raw)["state"],"NO_CHANGE")
        for a,v in ((None,lambda x:True),(lambda *x:False,lambda x:True),(lambda *x:True,None),(lambda *x:True,lambda x:False)):
            self.assertEqual(decide(self.raw,r,authorize=a,verify_artifact=v)["state"],"BLOCKED")
        def fail(*x):raise RuntimeError("resolver")
        self.assertEqual(decide(self.raw,r,authorize=fail)["state"],"BLOCKED")
    def test_mismatch_and_scope(self):
        e=next(x for x in self.rows if x["state"]=="CANDIDATE");r=self.req(e)
        for k,v in (("source_sha256","b"*64),("input_pcm_sha256","b"*64),("candidate_pcm_sha256","b"*64),("consumer","B01"),("route","unknown"),("route","timing_wsola")):
            self.assertEqual(decide(self.raw,dict(r,**{k:v}))["state"],"REJECTED")
        for k,v in (("scope","PRODUCTION"),("consumer","B04")):
            self.assertEqual(decide(self.raw,dict(r,**{k:v}))["state"],"BLOCKED")
        self.assertEqual(decide(self.raw,{"bad":1})["state"],"REJECTED")
    def test_evidence_drift(self):
        a=dict(self.raw);k=next(iter(a));a[k]+=b" "
        with self.assertRaises(ValueError):decide(a)
