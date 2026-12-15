import unittest
import numpy as np
from r49_offset_diagnostic import diagnose_offset
class Tests(unittest.TestCase):
    def sig(self,sr=44100,seconds=16):
        t=np.arange(sr*seconds,dtype=np.float64)/sr
        return t,np.column_stack((.25*np.sin(2*np.pi*55*t)+.1*np.sin(2*np.pi*440*t),.2*np.sin(2*np.pi*65*t)+.08*np.sin(2*np.pi*613*t)))
    def test_known_dc_both_rates(self):
        for sr in (44100,48000):
            t,x=self.sig(sr);x=(x+np.array([.003,-.002])).astype('<f4'); raw=x.tobytes();q=diagnose_offset(x,sr)
            self.assertEqual([v['state'] for v in q['channels']],['STABLE_OFFSET_CANDIDATE']*2)
            for v,w in zip(q['channels'],[.003,-.002]):self.assertAlmostEqual(v['median_4s'],w,places=7)
            self.assertEqual(x.tobytes(),raw);self.assertFalse(q['repair_authority'])
    def test_clean_bass_and_hum(self):
        t,x=self.sig();x[:,0]+=.05*np.sin(2*np.pi*50*t+.7);x[:,1]+=.05*np.sin(2*np.pi*60*t+1.2)
        self.assertEqual([v['state'] for v in diagnose_offset(x.astype('<f4'),44100)['channels']],['NO_STABLE_OFFSET_ABOVE_THRESHOLD']*2)
    def test_slow_drift_not_constant(self):
        t,x=self.sig();x+=.02*np.sin(2*np.pi*.08*t+.8)[:,None]+.004
        self.assertTrue(all(v['state']!='STABLE_OFFSET_CANDIDATE' for v in diagnose_offset(x.astype('<f4'),44100)['channels']))
    def test_transient_and_tail(self):
        t,x=self.sig();x[123,0]+=1.;x=np.concatenate([x,np.zeros((123,2))]).astype('<f4')
        q=diagnose_offset(x,44100);self.assertEqual(q['tail_frames'],123);self.assertTrue(all(v['state']!='STABLE_OFFSET_CANDIDATE' for v in q['channels']))
    def test_invalid_and_silence(self):
        self.assertEqual(diagnose_offset(np.zeros((12*44100,2),dtype='<f4'),44100)['channels'][0]['state'],'LOW_ENERGY_UNDETERMINED')
        with self.assertRaises(ValueError):diagnose_offset(np.zeros((44100,2),dtype='<f4'),44100)
        with self.assertRaises(ValueError):diagnose_offset(np.full((12*44100,2),np.nan,dtype='<f4'),44100)
    def test_finite_window_limitation(self):
        # Extremely slow waveform can resemble DC; never emit authority.
        t,x=self.sig();x+=.003*np.cos(2*np.pi*.0001*t)[:,None]
        q=diagnose_offset(x.astype('<f4'),44100)
        self.assertFalse(q['repair_authority']);self.assertEqual(q['interpretation'],'FINITE_WINDOW_OBSERVATION_NOT_DEFECT')
if __name__=='__main__':unittest.main()
