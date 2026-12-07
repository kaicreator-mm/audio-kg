import unittest
import v02_dev_wave as v
class TestDevWave(unittest.TestCase):
    def test_rate_scope(self):
        c=dict(sample_rate_hz=48000,frame_count=48000*264,source_channels=2)
        a=dict(format="audio-kg-r82-development-wave/1",clock=c,ordinal=13,acceptedClaims=0)
        v.batch.batch_clock_gate(c,geometry_profile="R82_DEV_13_20",authority=a)
        for bad in (dict(a,ordinal=14),dict(a,clock=dict(c,frame_count=1)),None):
            with self.assertRaises(ValueError):v.batch.batch_clock_gate(c,geometry_profile="R82_DEV_13_20",authority=bad)
        with self.assertRaises(ValueError):v.batch.batch_clock_gate(c)
    def test_scope(self):
        p=dict(dev=list(range(60)),iteration_candidate=list(range(60,80)),locked_final_candidate=list(range(80,100)))
        self.assertEqual(v.select(p,[5,6,7,8],list(range(4))),list(range(4,8)))
        self.assertEqual(v.select(p,[13,14,15,16],list(range(12))),list(range(12,16)))
        self.assertEqual(v.select(p,[37,38,39,40],list(range(36))),list(range(36,40)))
        for ords,prior in [([1,2,3,4],[]),([5,6,7,8],[4]),([60,61,62,63],[])]:
            with self.assertRaises(ValueError):v.select(p,ords,prior)
        with self.assertRaises(ValueError):v.select(dict(p,locked_final_candidate=list(range(79,99))),[5,6,7,8],[])
if __name__=="__main__":unittest.main()
