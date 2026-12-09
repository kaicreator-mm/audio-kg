import unittest
import numpy as np
from .vocal_resonance import describe,poles,SIZE,RATE
from .evaluate_vocal_r3_resonance import run,match
class ResonanceTests(unittest.TestCase):
    def test_silence(self):self.assertEqual(describe(np.zeros(SIZE))["state"],"UNAVAILABLE")
    def test_constant(self):self.assertEqual(describe(np.ones(SIZE))["state"],"UNAVAILABLE")
    def test_invalid(self):
        with self.assertRaises(ValueError):describe(np.zeros(10))
        with self.assertRaises(ValueError):describe(np.zeros(SIZE),0)
    def test_periodic(self):
        x=np.sin(2*np.pi*250*np.arange(SIZE)/RATE);q=describe(x,250)
        self.assertGreater(q["lag_correlation"],.99);self.assertLess(q["high_band_share"],.001)
    def test_noise(self):
        q=describe(np.random.default_rng(1).normal(size=SIZE),250)
        self.assertLess(abs(q["lag_correlation"]),.2);self.assertGreater(q["high_band_share"],.4)
    def test_scale(self):
        x=np.random.default_rng(2).normal(size=SIZE);a,b=describe(x),describe(x*.1)
        np.testing.assert_allclose([q["hz"] for q in a["order10"]],[q["hz"] for q in b["order10"]])
    def test_controls(self):
        r=run();self.assertEqual(len(r),30);self.assertTrue(all(q["routes"]["pitch_guard"]["predicted"]<=q["routes"]["agreement"]["predicted"] for q in r))
    def test_matching(self):self.assertEqual(match([300,450],[390])["tp"],1)
