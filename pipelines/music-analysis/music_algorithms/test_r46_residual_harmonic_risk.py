import unittest
import numpy as np
from .r46_residual_harmonic_risk import observe, _digest

class TestRisk(unittest.TestCase):
    def setUp(self):
        t=np.arange(44100)/44100
        self.v=np.stack([.2*np.sin(2*np.pi*220*t),-.2*np.sin(2*np.pi*220*t)],axis=1).astype("<f4")
        self.other=np.stack([.2*np.sin(2*np.pi*333*t),.2*np.sin(2*np.pi*333*t)],axis=1).astype("<f4")
        self.i=[dict(first_center_frame=4410,last_center_frame=13230,f0_hz=[220.]*21,marks=list(range(4410,13230,200)))]
    def call(self,m,s=None,**kw):
        s=self.v if s is None else s
        p=dict(rate=44100,clock_id="fixture",mix_pcm_sha256=_digest(m),stem_pcm_sha256=_digest(s),intervals=self.i,read_only=True)
        p.update(kw)
        return observe(m,s,**p)
    def test_shared(self):
        x=self.call(self.v*2)
        self.assertEqual((x["state"],x["flagged_centers"],x["risk_intervals"]),("OBSERVED",21,1))
    def test_clean_residual_not_purity(self):
        x=self.call(self.v.copy())
        self.assertEqual(x["flagged_centers"],0)
        self.assertFalse(x["vocal_truth"])
        self.assertFalse(x["execution_authority"])
        self.assertEqual(x["editable_regions"],[])
    def test_different_tone(self):
        x=self.call(self.v+self.other)
        self.assertEqual(x["risk_intervals"],0)
    def test_stereo_no_downmix_cancellation(self):
        self.assertEqual(self.call(self.v*2)["risk_intervals"],1)
    def test_readonly(self):
        self.assertEqual(self.call(self.v,read_only=False)["reason"],"READ_ONLY_REQUIRED")
    def test_rate(self):
        self.assertEqual(self.call(self.v,rate=48000)["reason"],"UNSUPPORTED_RATE")
    def test_hash(self):
        self.assertEqual(self.call(self.v,mix_pcm_sha256="bad")["reason"],"PCM_HASH")
    def test_clock(self):
        self.assertEqual(self.call(self.v,clock_id="")["reason"],"CLOCK")
    def test_geometry(self):
        self.assertEqual(self.call(self.v[:40000])["reason"],"GEOMETRY")
    def test_bad_f0(self):
        i=[dict(self.i[0],f0_hz=[float("nan")]*21)]
        self.assertEqual(self.call(self.v,intervals=i)["reason"],"F0")
    def test_bad_marks(self):
        i=[dict(self.i[0],marks=[5000,5000])]
        self.assertEqual(self.call(self.v,intervals=i)["reason"],"MARKS")
    def test_duplicate_interval(self):
        self.assertEqual(self.call(self.v,intervals=self.i*2)["reason"],"INTERVAL_GEOMETRY")
    def test_nonfinite(self):
        m=self.v.copy();m[5000,0]=np.nan
        self.assertEqual(self.call(m)["reason"],"NONFINITE")
    def test_immutable(self):
        m=self.v*2; before=(_digest(m),_digest(self.v));self.call(m)
        self.assertEqual(before,(_digest(m),_digest(self.v)))
if __name__=="__main__":
    unittest.main(verbosity=2)
