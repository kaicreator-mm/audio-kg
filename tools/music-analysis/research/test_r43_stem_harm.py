import unittest
import numpy as np
from r43_stem_harm import measure, digest


class StemHarm(unittest.TestCase):
    def setUp(self):
        self.d = np.tile(np.array([-.25,.25],dtype='<f4'),1024)
        self.f = self.d.copy()
        self.s = (512,1536)

    def run_pair(self, c, **kw):
        return measure(self.d,self.f,c,self.s,**{
            'sample_rate':48000,'expected_frozen_sha256':digest(self.f),**kw})

    def test_dc_and_peak(self):
        c=self.f.copy(); c[512:1536]+=.125
        r=self.run_pair(c)
        self.assertEqual(r['candidate']['dc_signed'],.125)
        self.assertEqual(r['candidate']['dc_error_abs'],.125)
        self.assertEqual(r['candidate']['sample_peak'],.375)
        self.assertEqual(r['candidate_minus_baseline']['direct_residual_rms'],.125)
        self.assertTrue(r['outside_byte_exact'])
        self.assertEqual(r['quality'],'NOT_ASSESSED')
        self.assertFalse(r['execution_authority'])
        print('DC_PEAK',r['candidate'],flush=True)

    def test_full_scale_and_negative_dc(self):
        c=self.f.copy();c[512:1536]=-1
        r=self.run_pair(c)
        self.assertEqual(r['candidate']['full_scale_samples'],1024)
        self.assertEqual(r['candidate']['dc_signed'],-1)
        self.assertEqual(r['candidate']['sample_peak_error_abs'],.75)
        self.assertEqual(r['true_peak'],'NOT_MEASURED')
        self.assertEqual(r['clipping_history'],'NOT_ASSESSED')

    def test_byte_exact_and_identity(self):
        self.f[0]=0.; self.d[0]=0.
        c=self.f.copy();c[0]=-0.
        r=self.run_pair(c)
        self.assertFalse(r['outside_byte_exact'])
        self.assertTrue(all(x==0 for x in r['candidate_minus_baseline'].values()))
        self.assertTrue(self.run_pair(self.f.copy())['outside_byte_exact'])

    def test_reject(self):
        for x in (self.f[:-1], self.f.astype(float), np.full_like(self.f,np.nan),np.full_like(self.f,1.01)):
            with self.assertRaises(ValueError): self.run_pair(x)
        for kw in ({'sample_rate':44100},{'sample_rate':True},{'expected_frozen_sha256':'0'*64}):
            with self.assertRaises(ValueError): self.run_pair(self.f,**kw)
        with self.assertRaises(ValueError):
            measure(self.d,self.f,self.f,(0,1023),sample_rate=48000,expected_frozen_sha256=digest(self.f))

if __name__=='__main__': unittest.main(verbosity=2)
