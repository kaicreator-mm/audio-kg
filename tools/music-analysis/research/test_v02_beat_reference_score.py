import itertools
import unittest
from functools import lru_cache
from v02_beat_reference_score import match, score, metrics, paired

class Tests(unittest.TestCase):
    def test_inclusive_tolerance(self):
        for rate in (22050,44100,48000):
            edge=7*rate//100
            self.assertEqual(score([rate],[rate+edge],0,2*rate,rate)['matched_events'],1)
            self.assertEqual(score([rate],[rate+edge+1],0,2*rate,rate)['matched_events'],0)

    def test_one_to_one(self):
        z=score([100,110],[105],0,200,1000)
        self.assertEqual((z['matched_events'],z['missed_events'],z['extra_events']),(1,1,0))
        z=score([100],[99,101],0,200,1000)
        self.assertEqual((z['matched_events'],z['missed_events'],z['extra_events']),(1,0,1))

    def test_exclusion(self):
        z=score([90,105,120],[95,115,125],0,200,1000,excluded=[(100,120)])
        self.assertEqual((z['matched_events'],z['excluded_reference_events'],z['excluded_prediction_events'],z['evaluated_frames']),(2,1,1,180))
        z=score([90],[110],0,200,1000,excluded=[(95,105)])
        self.assertEqual(z['matched_events'],0)

    def test_half_double(self):
        z=metrics(score([100,300,500,700],[100,500],0,1000,1000))
        self.assertEqual((z['precision'],z['recall'],z['f1']),(1,.5,2/3))
        self.assertTrue(z['half_double_diagnostic']['exact_half_count'])
        z=metrics(score([100,500],[100,300,500,700],0,1000,1000))
        self.assertTrue(z['half_double_diagnostic']['exact_double_count'])

    def test_empty(self):
        self.assertIsNone(metrics(score([],[],0,100,1000))['f1'])
        self.assertEqual(metrics(score([10],[],0,100,1000))['f1'],0)
        self.assertEqual(metrics(score([],[10],0,100,1000))['f1'],0)

    def test_bad_input(self):
        for ref in ([20,20],[30,20],[100],[-1]):
            with self.assertRaises(ValueError):score(ref,[],0,100,1000)
        with self.assertRaises(ValueError):score([],[],0,100,1000,excluded=[(10,30),(20,40)])

    def test_paired(self):
        def item(h,rate):
            return dict(source=h,group=h,rate=rate,lo=0,hi=rate,reference=[rate//2],predictions={'a':[rate//2],'b':[]})
        a=item('a',44100); b=item('b',48000); z=paired([a,b])
        self.assertEqual(z['evaluated_seconds'],2)
        self.assertEqual(z['routes']['a']['f1'],1)
        self.assertEqual(z['routes']['b']['f1'],0)
        with self.assertRaises(ValueError):paired([a,a])
        b['predictions'].pop('b')
        with self.assertRaises(ValueError):paired([a,b])

    def test_exhaustive_against_dp(self):
        sets=[tuple(v for v,flag in zip(range(0,50,10),mask) if flag) for mask in itertools.product((False,True),repeat=5)]
        for r in sets:
            for p in sets:
                @lru_cache(None)
                def oracle(i,j):
                    if i==len(r) or j==len(p):return 0
                    return max(oracle(i+1,j),oracle(i,j+1),1+oracle(i+1,j+1) if abs(r[i]-p[j])<=14 else 0)
                self.assertEqual(match(r,p,200),oracle(0,0))

if __name__=='__main__':unittest.main()
