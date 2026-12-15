import unittest
import numpy as np
from song_assets.r48_paired_diagnostics import diagnose
class TestPaired(unittest.TestCase):
    def fixture(self):
        t=np.arange(44103)/44100
        g=np.column_stack((1.1*np.sin(2*np.pi*440*t),.8*np.sin(2*np.pi*613*t))).astype('<f4')
        e=(g.astype(float)*10**(-3/20)).astype('<f4')
        r=(g.astype(float)*10**(-2.3/20)).astype('<f4')
        return g,e,r
    def test_scalar_and_partial_tail(self):
        g,e,r=self.fixture();q=diagnose(g,e,r,44100,-3,-2.3)
        self.assertTrue(q['scalar_equivalent']);self.assertEqual(q['windows'],2)
        self.assertGreater(q['samples_over_unity'][0],0)
        self.assertEqual(q['samples_over_unity'][1:],[0,0])
    def test_local_mutation_detected(self):
        g,e,r=self.fixture();r[-1,0]+=.01
        self.assertFalse(diagnose(g,e,r,44100,-3,-2.3)['scalar_equivalent'])
    def test_refuse_invalid(self):
        g,e,r=self.fixture()
        for bad in (r[:-1],r.astype(float),np.full_like(r,np.nan)):
            with self.assertRaises(ValueError):diagnose(g,e,bad,44100,-3,-2.3)
        with self.assertRaises(ValueError):diagnose(g,e,r,44100,-3,0)
if __name__=='__main__':unittest.main()
