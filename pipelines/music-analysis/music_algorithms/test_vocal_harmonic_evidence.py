import unittest
import numpy as np
from music_algorithms.vocal_harmonic_evidence import compare,SIZE,RATE
class HarmonicEvidence(unittest.TestCase):
    def tone(self,h,amp=1):
        return amp*np.sin(2*np.pi*h*np.arange(SIZE)/RATE)
    def test_quiet_scale(self):
        a=self.tone(220)+.5*self.tone(660);b=self.tone(220,.4)
        p=compare(a,b,220)["stem"];q=compare(a*1e-4,b*1e-4,220)["stem"]
        self.assertAlmostEqual(p["vocal_harmonic_share"],q["vocal_harmonic_share"],12)
        self.assertAlmostEqual(p["vocal"]["odd_fraction"],q["vocal"]["odd_fraction"],12)
    def test_octave_odd_evidence(self):
        a=self.tone(220)+.5*self.tone(660);b=self.tone(440)
        p=compare(a,b,440,220)["octave_pair"]
        self.assertGreater(p["lower"]["vocal"]["odd_fraction"],.9)
        self.assertLess(p["lower"]["residual"]["odd_fraction"],.01)
        self.assertEqual(p["lower"]["vocal"]["f0_hz"],220)
    def test_shared_periodic_source(self):
        a=self.tone(220);z=compare(a,a,220)
        self.assertAlmostEqual(z["stem"]["vocal_harmonic_share"],.5)
        self.assertEqual(z["identity"],"NOT_ASSESSED")
    def test_zero(self):
        z=compare(np.zeros(SIZE),np.zeros(SIZE),220)
        self.assertIsNone(z["stem"]["vocal_harmonic_share"])
        self.assertIsNone(z["stem"]["vocal"]["odd_fraction"])
    def test_non_octave(self):
        self.assertIsNone(compare(self.tone(220),self.tone(330),220,330)["octave_pair"])
    def test_invalid(self):
        for a,b,h in [(np.zeros(1),np.zeros(SIZE),220),(np.full(SIZE,np.nan),np.zeros(SIZE),220),(np.zeros(SIZE),np.zeros(SIZE),0)]:
            with self.assertRaises(ValueError):compare(a,b,h)
