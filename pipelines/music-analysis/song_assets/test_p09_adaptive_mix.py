"""Independent focused trigger/feature integrity controls, not detector accuracy."""
import unittest,copy
import numpy as np
import sap_v2_contract as c
import p09_adaptive_mix as a
class Adaptive(unittest.TestCase):
    def fixture(self):
        r=22050;n=8*r;f=np.ones((12,1+n//512),dtype="<f4")
        return dict(stage="STATIC",source_sha256="a"*64,clock=dict(sample_rate_hz=r,frame_count=n,source_channels=1),hop=512,feature=f.tolist(),feature_sha256=a.sha(f.tobytes()),beat_candidates=list(range(0,n,r//2)),periodicity=[dict(bpm=120,autocorrelation=.9)],shared_feature_calls=1,acceptedClaims=0)
    def test_positive_shared_feature(self):
        z=self.fixture();h=a.sha(c.canonical(z));r=a.supplement(z,h,authorize=lambda p,v:p==h and v==z)
        self.assertEqual(r["route"],"BEAT_SYNC_CQT");self.assertEqual(r["shared_feature_calls"],0)
        self.assertEqual(r["rows"][0][0],0);self.assertEqual(r["rows"][-1][1],z["clock"]["frame_count"])
        self.assertEqual(r["chord_truth"],"NOT_ASSESSED")
    def test_actual_evidence_gate_negative(self):
        z=self.fixture();z["periodicity"]=[dict(bpm=65,autocorrelation=.9),dict(bpm=130,autocorrelation=.85)]
        h=a.sha(c.canonical(z));self.assertEqual(a.trigger(z,h,authorize=lambda *x:True)["reason"],"HALF_DOUBLE_AMBIGUITY")
        with self.assertRaisesRegex(ValueError,"no eligible"):a.supplement(z,h,authorize=lambda *x:True)
    def test_authority_and_tamper(self):
        z=self.fixture();h=a.sha(c.canonical(z))
        with self.assertRaisesRegex(ValueError,"static authority"):a.supplement(z,h,authorize=lambda *x:False)
        bad=copy.deepcopy(z);bad["feature"][0][0]=.25
        with self.assertRaisesRegex(ValueError,"static authority"):a.supplement(bad,h,authorize=lambda *x:True)
        with self.assertRaisesRegex(ValueError,"feature pin"):a.supplement(bad,a.sha(c.canonical(bad)),authorize=lambda *x:True)
if __name__=="__main__":unittest.main()
