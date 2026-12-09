import unittest,copy
import numpy as np
from v02_r31_reference_observer import measure,GROUP
from v02_r31_timbre_complement import complement
class ComplementTests(unittest.TestCase):
    def setUp(self):
        t=np.arange(GROUP+9)/16000
        self.x=(.2*np.sin(2*np.pi*440*t)).astype(np.float32)
        self.q=measure(self.x,[(0,0.)])
    def test_missing_pitch(self):
        q=complement(self.x,self.q);g=q["complementary"]["groups"][0]
        self.assertEqual(g["harmonic_state"],"UNKNOWN_PITCH_OR_SUPPORT")
        self.assertEqual(len(g["frames"]),6)
        self.assertTrue(all(f["cepstral"] is not None for f in g["frames"]))
        self.assertTrue(all(f["resonance"]["lag_correlation"] is None for f in g["frames"]))
    def test_support(self):
        q=complement(self.x,self.q)["complementary"];f=q["groups"][0]["frames"][0]
        self.assertEqual(f["cepstral_support"],[0,2048]);self.assertEqual(f["resonance_support"],[512,1536]);self.assertEqual(q["tail_samples"],9)
    def test_silence(self):
        x=np.zeros_like(self.x);q=complement(x,self.q)["complementary"]["groups"][0]["frames"]
        self.assertTrue(all(f["cepstral"] is None and f["resonance"]["state"]=="UNAVAILABLE" for f in q))
    def test_geometry(self):
        q=copy.deepcopy(self.q);q["groups"][0]["frame_centers"][0]+=1
        with self.assertRaises(ValueError):complement(self.x,q)
    def test_baseline_unchanged(self):
        q=complement(self.x,self.q);self.assertEqual({k:v for k,v in q.items() if k!="complementary"},self.q)
    def test_nonfinite(self):
        x=self.x.copy();x[0]=np.nan
        with self.assertRaises(ValueError):complement(x,self.q)
