import unittest
import numpy as np
import r04_matched_strategy as r
class Matched(unittest.TestCase):
    def test_gate_and_time_coverage(self):
        n=8*r.RATE
        c=np.zeros((12,n//512+1));c[[0,4,7]]=1
        z=r.compare(c,[],[],n,512)
        self.assertEqual(z["fixed"]["labeled_frames"],n)
        self.assertEqual(z["fixed"],z["adaptive"])
        self.assertFalse(z["supplement_executed"])
        self.assertIsNone(z["fixed_enhanced"])
        self.assertEqual(z["disagreement_frames"],0)
    def test_eligible_route_and_abstention(self):
        n=8*r.RATE;c=np.zeros((12,n//512+1))
        beats=list(range(0,n,r.RATE//2))
        z=r.compare(c,beats,[{"bpm":120,"autocorrelation":.9}],n,512)
        self.assertTrue(z["supplement_executed"])
        self.assertEqual(z["route"],"BEAT_SYNC_CQT")
        self.assertEqual(z["fixed"]["labeled_frames"],0)
        self.assertEqual(z["adaptive"]["labeled_frames"],0)
        self.assertEqual(z["fixed_enhanced"],z["adaptive"])
        self.assertEqual(z["trigger_accuracy"],"NOT_ASSESSED")
    def test_geometry_and_nonfinite(self):
        with self.assertRaises(ValueError):r.compare(np.zeros((12,10)),[],[],3*r.RATE,512)
        with self.assertRaises(ValueError):r.compare(np.full((12,350),np.nan),[],[],8*r.RATE,512)
if __name__=="__main__":unittest.main()
