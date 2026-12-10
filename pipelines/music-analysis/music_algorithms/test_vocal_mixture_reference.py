import unittest,numpy as np
from .vocal_mixture_reference import score,band_errors
class ReferenceTests(unittest.TestCase):
    def setUp(self):
        t=np.arange(4410)/44100;self.v=np.stack([np.sin(2*np.pi*400*t)]*2,1)*.1;self.o=np.stack([np.sin(2*np.pi*100*t)]*2,1)*.2;self.m=self.v+self.o
    def test_exact(self):
        z=score(self.m,self.v,self.o,self.v,self.o)
        self.assertLess(z["routes"]["original"]["joint_error_rms"],1e-12)
    def test_cancel(self):
        z=score(self.m,self.v+.1*self.o,self.o-.1*self.o,self.v,self.o)
        self.assertLess(z["routes"]["original"]["mix_relative_rms"],1e-12);self.assertGreater(z["routes"]["original"]["joint_error_rms"],0)
    def test_preserve(self):
        z=score(self.m,self.v,self.o*.7,self.v,self.o)
        self.assertLess(z["routes"]["preserve_vocal"]["joint_error_rms"],1e-12)
    def test_band(self):
        b=band_errors(self.o*.5,self.o);self.assertAlmostEqual(b[0]["relative_rms"],.5);self.assertGreater(b[0]["reference_energy_share"],.99)
    def test_silence(self):
        a=np.zeros_like(self.m);self.assertIsNone(band_errors(a,a)[0]["relative_rms"]);self.assertIsNone(score(a,a,a,a,a)["routes"]["original"]["vocal_relative_rms"])
    def test_shape(self):
        with self.assertRaises(ValueError):score(self.m,self.v,self.o,self.v[:-1],self.o)
