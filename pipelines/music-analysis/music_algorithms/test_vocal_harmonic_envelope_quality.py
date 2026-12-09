import unittest
import numpy as np
from vocal_harmonic_envelope_quality import assess,centered_rms
from vocal_harmonic_envelope import RATE,SIZE
class QualityTests(unittest.TestCase):
    def setUp(self):
        t=np.arange(SIZE)/RATE;self.p=np.array([420,470,520,570,620,670]);self.x=np.array([sum(np.sin(2*np.pi*k*f*t)/k for k in range(1,int(4000/f)+1)) for f in self.p])
    def test_center(self):self.assertAlmostEqual(centered_rms([1,2,3],[9,10,11]),0)
    def test_gain(self):
        a=assess(self.x,self.p);b=assess(self.x*np.arange(1,7)[:,None],self.p)
        self.assertEqual(a['base_supported_points'],b['base_supported_points'])
        for u,v in zip(a['heldout'],b['heldout']):
            if u['centered_rmse_log'] is not None:self.assertAlmostEqual(u['centered_rmse_log'],v['centered_rmse_log'],places=9)
    def test_fixed(self):
        q=assess(np.tile(self.x[3],(6,1)),[570]*6);self.assertEqual(q['base_supported_points'],0);self.assertIsNone(q['temporal_halves']['centered_rmse_log']);self.assertTrue(all(x['centered_rmse_log'] is None for x in q['heldout']))
    def test_one(self):self.assertIsNone(assess(self.x[:1],self.p[:1])['temporal_halves']['centered_rmse_log'])
    def test_silence(self):self.assertIsNone(assess(np.zeros_like(self.x),self.p))
    def test_bounds(self):
        for val in (0,.04,float('nan')):
            with self.assertRaises(ValueError):assess(self.x,self.p,perturbation=val)
    def test_scope(self):
        q=assess(self.x,self.p);self.assertFalse(q['production_adoption']);self.assertEqual(len(q['heldout']),6);self.assertEqual(q['source_identity'],'NOT_ASSESSED')
