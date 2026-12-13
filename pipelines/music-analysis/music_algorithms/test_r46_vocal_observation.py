import unittest
import numpy as np
from .r46_vocal_observation import observe_paired,digest

def fixture(leak=.1,same=False):
    t=np.arange(48000)/48000
    a=(.25*np.sin(2*np.pi*220*t)).astype("<f4")
    b=(.25*np.sin(2*np.pi*(220 if same else 330)*t)).astype("<f4")
    m=(a+b).astype("<f4")
    v=(a+leak*b).astype("<f4")
    o=(m-v).astype("<f4")
    return m,v,o,a,b

class PairedTest(unittest.TestCase):
    def call(self,m,v,o,**kw):
        a=dict(clock_id="native",expected_hashes=[digest(x) for x in (m,v,o)],generated_dev=True)
        a.update(kw)
        return observe_paired(m,v,o,**a)
    def test_paired_leak(self):
        m,v,o,a,b=fixture(.35)
        r=self.call(m,v,o,clean_pair=(a,b))
        self.assertEqual(r["state"],"OBSERVATION",r)
        self.assertAlmostEqual(r["reference_metrics"]["accompaniment_gain"],.35,places=5)
        self.assertLess(r["reconstruction_residual"],1e-10)
        self.assertFalse(r["execution_authority"])
        print("leak_gain",r["reference_metrics"]["accompaniment_gain"],"closure",r["reconstruction_residual"])
    def test_mixture_consistency_not_purity(self):
        m,v,o,a,b=fixture(.6)
        r=self.call(m,v,o)
        self.assertEqual(r["reference_state"],"UNKNOWN")
        self.assertIsNone(r["reference_metrics"])
        self.assertLess(r["reconstruction_residual"],1e-10)
    def test_shared_periodicity_refusal(self):
        m,v,o,a,b=fixture(.4,True)
        r=self.call(m,v,o)
        self.assertTrue(all(f["state"]=="AMBIGUOUS_SHARED_PERIODICITY" and f["f0_hz"] is None for f in r["pitch_frames"]))
        self.assertEqual(self.call(m,v,o,clean_pair=(a,b))["reason"],"REFERENCE_NOT_IDENTIFIABLE")
    def test_native_clock_and_f0(self):
        m,v,o,a,b=fixture(0)
        r=self.call(m,v,o)
        self.assertEqual(r["rate"],48000)
        self.assertEqual(r["pitch_frames"][0]["sample"],960)
        self.assertTrue(all(f["state"]=="OBSERVED_UNQUALIFIED" and abs(f["f0_hz"]-220)<2 for f in r["pitch_frames"]))
    def test_silent_vocal(self):
        m,v,o,a,b=fixture()
        r=self.call(m,np.zeros_like(m),m)
        self.assertTrue(all(f["state"]=="UNKNOWN_F0" for f in r["pitch_frames"]))
    def test_binding(self):
        m,v,o,a,b=fixture()
        self.assertEqual(self.call(m,v,o,expected_hashes=["bad"])["reason"],"SOURCE_BINDING")
        self.assertEqual(self.call(m,v,o,clock_id="")["reason"],"CLOCK_REQUIRED")
        self.assertEqual(self.call(m,v[:-1],o)["reason"],"NATIVE_GEOMETRY")
    def test_closure(self):
        m,v,o,a,b=fixture()
        self.assertEqual(self.call(m,v,np.zeros_like(o))["reason"],"MIXTURE_RESIDUAL")
    def test_scope(self):
        m,v,o,a,b=fixture()
        self.assertEqual(self.call(m,v,o,generated_dev=False)["reason"],"GENERATED_SCOPE_REQUIRED")
if __name__=="__main__":
    unittest.main()
