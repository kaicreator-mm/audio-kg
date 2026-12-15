import unittest
import numpy as np
from r49_mix_observation import observe
class Tests(unittest.TestCase):
    def test_native_two_rates(self):
        for sr in (44100,48000):
            t=np.arange(sr+13)/sr; x=np.column_stack((.4*np.sin(2*np.pi*440*t),.3*np.sin(2*np.pi*613*t))).astype('<f4'); raw=x.tobytes(); q=observe(x,sr); self.assertEqual(q['windows'],2); self.assertEqual(q['over_unity_samples'],0); self.assertEqual(q['plateau_run_count'],0); self.assertEqual(q['second_difference_candidate_count'],0); self.assertEqual(x.tobytes(),raw)
    def test_injected_observations(self):
        sr=44100; x=np.zeros((sr*2,2),dtype='<f4'); x[:,0]=.02; x[100,0]=1.1; x[sr-1:sr+3,1]=.9; q=observe(x,sr); self.assertEqual(q['over_unity_samples'],1); self.assertEqual(q['plateau_candidates'][0]['range'],[sr-1,sr+3]); self.assertTrue(any(z['range'][0]<=100<z['range'][1] for z in q['second_difference_top'])); self.assertGreater(q['active_dc_same_sign_fraction'][0] or 0,0)
    def test_refuse(self):
        for x,s in [(np.zeros((44100,1),dtype='<f4'),44100),(np.zeros((44100,2)),44100),(np.full((44100,2),np.nan,dtype='<f4'),44100),(np.zeros((44100,2),dtype='<f4'),32000)]:
            with self.assertRaises(ValueError): observe(x,s)
if __name__=='__main__': unittest.main()
