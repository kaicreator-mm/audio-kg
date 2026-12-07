import unittest
import sap
import v01_cpu_control as v
class Admission(unittest.TestCase):
    def setUp(self):
        self.plan={"format":"fixture","arms":[]};self.head="1"*40
        self.raw=sap.canonical(dict(format="audio-kg-v01-cpu-admission/1",candidate_sha256=v.CANDIDATE,plan_sha256=sap.digest(sap.canonical(self.plan)),head=self.head,claim_comment=7477187909,decision="ADMIT_ONE_CPU_BATCH",ordinals=[3,4,5,6],max_attempts_per_stage=1,gpu_calls=0,provider_calls=0,asr_calls=0))
    def test_exact_constructed(self):
        self.assertEqual(v.admission(self.raw,self.plan,self.head,lambda r:r==self.raw),sap.digest(sap.canonical(self.plan)))
    def test_revoked_or_missing(self):
        for raw,verify in [(self.raw,lambda _:False),(b"{}",lambda _:True)]:
            with self.assertRaisesRegex(ValueError,"authority"):v.admission(raw,self.plan,self.head,verify)
    def test_scope_drift(self):
        for plan,head in [(dict(self.plan,other=True),self.head),(self.plan,"2"*40)]:
            with self.assertRaisesRegex(ValueError,"authority"):v.admission(self.raw,plan,head,lambda _:True)
if __name__=="__main__":unittest.main()
