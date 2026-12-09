import unittest
import numpy as np
from .vocal_vowel_context import features,fit,costs,cross_singer,LABELS,SIZE
class VowelTests(unittest.TestCase):
    def test_silence(self):self.assertIsNone(features(np.zeros(SIZE),220))
    def test_bad(self):
        with self.assertRaises(ValueError):features(np.zeros(10),220)
    def test_gain(self):
        x=np.random.default_rng(1).normal(size=SIZE)
        a,b=features(x,220),features(.1*x,220)
        np.testing.assert_allclose(a["combined"],b["combined"],atol=1e-9)
    def test_geometry(self):
        q=features(np.random.default_rng(1).normal(size=SIZE),220);self.assertEqual(len(q["combined"]),28)
    def test_balanced(self):
        with self.assertRaises(ValueError):cross_singer([])
    def test_group_cv(self):
        rows=[{"singer":s,"id":s+k,"label":k,"features":[{r:[float(i)] for r in ("pitch","band","cepstrum","combined")}]} for s in ("1","2","3") for i,k in enumerate(LABELS)]
        q=cross_singer(rows);self.assertEqual(len(q),60);self.assertTrue(all(x["prediction"]==x["label"] for x in q))
    def test_no_test_leak(self):
        rows=[{"label":k,"features":[{"band":[float(i)]}]} for i,k in enumerate(LABELS)]
        q=fit(rows,"band");self.assertEqual(int(np.argmin(costs([100.],q))),4)
