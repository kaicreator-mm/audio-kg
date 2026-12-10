import unittest
from .vocal_pitch_evaluation import evaluate,check_splits

class PitchEvaluationTests(unittest.TestCase):
    def test_known(self):
        r=evaluate([(0,220),(10,220),(20,0),(30,0),(40,None),(50,220)],
                   [(0,220),(10,440),(20,0),(30,220),(40,220),(50,None)])
        c=r["counts"];self.assertEqual((c["known"],c["unknown"],c["missing"],c["raw_pitch_correct"],c["raw_chroma_correct"],c["octave_error"],c["false_voiced"]),(5,1,1,1,2,1,1))
        self.assertAlmostEqual(r["metrics"]["raw_pitch_accuracy"],1/3)
    def test_no_interpolation(self):
        r=evaluate([(10,220),(20,220)],[(11,220)],1)
        self.assertEqual(r["counts"]["missing"],1)
    def test_no_reuse(self):
        with self.assertRaises(ValueError):evaluate([(10,220),(12,220)],[(11,220)],1)
    def test_unknown_not_unvoiced(self):
        r=evaluate([(0,None),(1,0)],[(0,220),(1,None)])
        self.assertEqual(r["counts"]["false_voiced"],0)
        self.assertEqual(r["counts"]["missing"],1)
        self.assertEqual(r["metrics"]["overall_accuracy"],0)
    def test_invalid(self):
        for ref in ([(0,220),(0,220)],[(0,-1)],[(0,float("nan"))]):
            with self.assertRaises(ValueError):evaluate(ref,[])
    def test_groups(self):
        self.assertEqual(check_splits([("a","dev"),("a","dev"),("b","cal")]),2)
        with self.assertRaises(ValueError):check_splits([("a","dev"),("a","test")])
