"""Source-free analytic engineering examples; not actual DEV qualification."""
import unittest
import numpy as np
import r43_frontier_metrics as m

class Metrics(unittest.TestCase):
    def test_pitch_denominator_and_ambiguous(self):
        truth = {str(i): dict(class_=None) for i in range(4)}
        truth = {"a":{"class":"TARGET","target_cents":100},
                 "b":{"class":"TARGET","target_cents":200},
                 "c":{"class":"CLEAN","target_cents":0},
                 "d":{"class":"AMBIGUOUS","target_cents":None}}
        out = {"a":dict(state="PREDICTED",target_cents=150,intervened=True),
               "b":dict(state="FAILED",target_cents=None,intervened=None),
               "c":dict(state="FAILED",target_cents=None,intervened=None),
               "d":dict(state="ABSTAIN",target_cents=None,intervened=False)}
        s=m.pitch_events(truth,out)
        self.assertEqual((s["selection_pct"],s["negative_worst_case_pct"],s["ambiguous_abstention_pct"]), (50,100,100))
        self.assertEqual(s["failed"],2)
        with self.assertRaises(ValueError): m.pitch_events(truth,{"a":out["a"]})
        out["d"] = dict(state="FAILED",target_cents=None,intervened=None)
        self.assertEqual(m.pitch_events(truth,out)["ambiguous_abstention_pct"],0)
    def test_pitch_render(self):
        s=m.pitch_render_error([100,200,300],[105,190,315])
        self.assertEqual(s["median_cents"],10)
        self.assertEqual(s["max_cents"],15)
    def test_formants(self):
        r=np.array([[500.,1500.],[700.,2000.]])
        s=m.formant_error(r,r*2,r*2**(.5),r*2**(.25))
        self.assertAlmostEqual(s["bypass_mae_cents"],1200)
        self.assertAlmostEqual(s["candidate_mae_cents"],300)
        self.assertAlmostEqual(s["improvement_pct"]["value"],75)
        self.assertAlmostEqual(s["candidate_minus_mature_cents"],-300)
        self.assertEqual(m.formant_error(r,r,r,r)["improvement_pct"]["state"],"ZERO_BASELINE")
        with self.assertRaises(ValueError): m.formant_error(r,r,r,r*0)
    def test_neutral_and_support(self):
        self.assertEqual(m.neutral_warp_residual([0.,1.],[0.,-2.])["max_abs_db"],3)
        s=m.support_change([0.,1.,0.],[.1,2.,0.],[False,True,False])
        self.assertAlmostEqual(s["max_abs"],.1)
        self.assertAlmostEqual(s["energy"],.01)
        with self.assertRaises(ValueError): m.support_change([0.,1.],[0.,1.],[0,1])
    def test_complex_spectral(self):
        r=np.ones((2,2),complex)
        b=r.copy();b[0,0]=3+2j
        c=r.copy();c[0,0]=2+1j;c[1,1]=1+.2j
        s=m.spectral_repair(r,b,b,c,[[True,False],[False,False]])
        self.assertAlmostEqual(s["candidate_improvement_db"]["value"],10*np.log10(4))
        self.assertAlmostEqual(s["observed_residual_energy"],.04)
        self.assertEqual(m.spectral_repair(r,b,b,r,[[True,False],[False,False]])["candidate_improvement_db"]["state"],"PERFECT_RECONSTRUCTION")
        with self.assertRaises(ValueError): m.spectral_repair(r,b,b,c,np.ones((2,2),bool))
    def test_stem_sdr_and_gain_sensitive_error(self):
        r=np.array([[1.],[-1.],[1.],[-1.]])
        n=np.array([[1.],[1.],[-1.],[-1.]])
        s=m.stem_restore(r,r+n,r+n*.5)
        self.assertAlmostEqual(s["improvement_db"],10*np.log10(4))
        self.assertAlmostEqual(s["relative_candidate_error"],.25)
        p=m.stem_restore(r,r+n,2*r)
        self.assertEqual(p["candidate_si_sdr"]["state"],"PERFECT_SCALE_MATCH")
        self.assertIsNone(p["improvement_db"])
        self.assertEqual(p["relative_candidate_error"],1)
    def test_reject_nonfinite_geometry(self):
        for b in ([float("nan")], [1.,2.]):
            with self.assertRaises(ValueError): m.pitch_render_error([1.],b)
        with self.assertRaises(ValueError): m.stem_restore([1.],[1.],[1.])
    def test_missing_negative_evidence(self):
        s=m.pitch_events({"a":{"class":"TARGET","target_cents":0}},
                         {"a":{"state":"ABSTAIN","target_cents":None,"intervened":False}})
        self.assertEqual(s["selection_pct"],0)
        self.assertIsNone(s["unnecessary_pct"])

if __name__ == "__main__":
    unittest.main(verbosity=2)
