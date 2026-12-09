import unittest
import numpy as np
from .vocal_vowel_open_set import band,score,calibrate,classify
from .vocal_vowel_context import features,LABELS,SIZE
class OpenSetTests(unittest.TestCase):
    def setUp(self):self.m=(np.zeros(12),np.ones(12),np.repeat(np.arange(5.)[:,None],12,axis=1));self.t={"distance_max":.5,"margin_min":.1}
    def test_silence(self):self.assertIsNone(band(np.zeros(SIZE)));self.assertIsNone(classify(None,self.m,self.t)["forced"])
    def test_equivalence(self):
        x=np.random.default_rng(5).normal(size=SIZE)
        np.testing.assert_allclose(band(x),features(x,220)["band"])
    def test_gain(self):
        x=np.random.default_rng(5).normal(size=SIZE)
        np.testing.assert_allclose(band(x),band(x*.1))
    def test_unknown_distance(self):self.assertIsNone(classify(np.ones(12)*99,self.m,self.t)["selective"])
    def test_unknown_margin(self):self.assertIsNone(classify(np.ones(12)*.5,self.m,self.t)["selective"])
    def test_candidate(self):self.assertEqual(classify(np.zeros(12),self.m,self.t)["selective"],"a")
    def test_invalid(self):
        with self.assertRaises(ValueError):band(np.zeros(3))
        with self.assertRaises(ValueError):score([float("nan")]*12,self.m)
    def test_calibrate(self):
        rows=[{"singer":s,"label":k,"features":[{"band":[float(i)]*12}]} for s in ("a","b","c") for i,k in enumerate(LABELS)]
        q=calibrate(rows);self.assertEqual(q["correct_calibration_windows"],15)
        self.assertEqual(q["distance_max"],0.)
