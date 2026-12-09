import unittest
from .vocal_pitch_fusion import combine
class FusionTests(unittest.TestCase):
    def test_agreement(self):
        self.assertAlmostEqual(combine(220,220,"consensus"),220)
        self.assertEqual(combine(0,0,"consensus"),0)
    def test_disagreement(self):
        for a,b in ((220,440),(220,0),(None,220)):
            self.assertIsNone(combine(a,b,"consensus"))
    def test_fallback(self):
        self.assertEqual(combine(220,440,"swift_fallback"),220)
        self.assertEqual(combine(0,440,"swift_fallback"),440)
        self.assertIsNone(combine(None,None,"swift_fallback"))
    def test_invalid(self):
        for a,b,p in ((-1,0,"consensus"),(float("nan"),0,"consensus"),(0,0,"bad")):
            with self.assertRaises(ValueError):combine(a,b,p)
