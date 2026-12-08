import unittest, numpy as np
from encoding_gain import encode_candidate,fidelity
class Gain(unittest.TestCase):
    def test_overrange(self):
        x=np.array([[-1.5,.1],[1.25,-.3],[.5,0]],dtype="<f4")
        b,m=encode_candidate(x,44100)
        self.assertEqual(m["clipped_samples"],0)
        self.assertLess(m["gain"],1)
        self.assertLess(fidelity(x,b,m["gain"])["max_abs_error"],4e-5)
    def test_quiet_no_amplification(self):
        x=np.zeros((8,2),dtype="<f4");x[0]=.25
        b,m=encode_candidate(x,48000)
        self.assertEqual(m["gain"],1)
        self.assertEqual(fidelity(x,b,1)["rmse"],0)
    def test_nonfinite(self):
        with self.assertRaises(ValueError):encode_candidate(np.array([[np.inf]],dtype="<f4"),44100)
