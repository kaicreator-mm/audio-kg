import unittest
from observed_bottlenecks import scenario
class Test(unittest.TestCase):
    def test_overlap_and_bound(self):
        t=[[('separation',2),('vocal_pitch',3),('asr_omni',2)] for _ in range(2)]
        self.assertEqual(scenario(t,1)['modeled_seconds'],14)
        r=scenario(t,2);self.assertEqual(r['tracks'],2);self.assertEqual(r['peak_inflight'],2);self.assertLess(r['modeled_seconds'],14)
    def test_invalid(self):
        with self.assertRaises(ValueError):scenario([[('separation',-1)]],2)
        with self.assertRaises(ValueError):scenario([[('separation',1)]],0)
if __name__=='__main__':unittest.main()
