import unittest
import numpy as np
from .vocal_adaptive_harmonic import bank,fit
from .vocal_harmonic_nmf import dictionary,fit as fixed
class AdaptiveTests(unittest.TestCase):
    def test_bank(self):
        d=bank([220,330]);self.assertEqual(d.shape,(513,6))
        np.testing.assert_allclose(d[:,::3],dictionary([220,330]))
        np.testing.assert_allclose(np.linalg.norm(d,axis=0),1)
    def test_silence(self):
        r=fit(np.zeros((2,513)),[220,330]);self.assertIsNone(r["relative_error"]);self.assertEqual(r["activations"].sum(),0)
    def test_atom(self):
        x=bank([220,330])[:,2][None,:]
        r=fit(x,[220,330],200)
        self.assertLess(r["relative_error"],fixed(x,[220,330],200)["relative_error"])
        self.assertEqual(np.argmax(r["activations"][0]),0)
    def test_gain(self):
        x=bank([220,330])[:,2][None,:]
        np.testing.assert_allclose(fit(x*3,[220,330])["activations"],fit(x,[220,330])["activations"]*3)
    def test_invalid(self):
        for x,f in ((np.ones((2,10)),[220]),(np.ones((2,513)),[220,220]),(-np.ones((2,513)),[220])):
            with self.assertRaises(ValueError):fit(x,f)
