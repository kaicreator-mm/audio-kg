import unittest
import numpy as np
from .vocal_acoustic_onset import detect,compose,HOP
class OnsetTests(unittest.TestCase):
    def test_silence(self):self.assertEqual(detect(np.zeros(16000)),[])
    def test_attack(self):
        t=np.arange(16000)/16000;x=np.sin(2*np.pi*220*t)*np.where(t<.5,.1,1.)
        self.assertTrue(any(abs(q["sample"]-8000)<=1024 for q in detect(x)))
    def test_compose(self):
        r=[(i*HOP,220.) for i in range(100)]
        q=compose(r,[{"sample":50*HOP}]);self.assertEqual(q["union_boundaries"],[50*HOP])
        self.assertEqual(sum(s["frames"] for s in q["regions"]),100)
    def test_merge(self):
        r=[(i*HOP,220. if i<50 else 330.) for i in range(100)]
        q=compose(r,[{"sample":51*HOP}]);self.assertEqual(q["union_boundaries"],[50*HOP])
        self.assertEqual(q["boundary_evidence"][0]["onset_samples"],[51*HOP])
    def test_gap(self):
        r=[(i*HOP,220. if i!=50 else 0.) for i in range(100)]
        q=compose(r,[{"sample":50*HOP}]);self.assertEqual(q["union_boundaries"],[])
        self.assertEqual(sum(s["frames"] for s in q["regions"]),99)
    def test_invalid(self):
        with self.assertRaises(ValueError):detect(np.ones((16000,2)))
