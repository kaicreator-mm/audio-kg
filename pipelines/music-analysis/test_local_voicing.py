import unittest
from unittest.mock import patch
import numpy as np
from music_algorithms import vocal_frames, local_voicing, vocal_contour

def tone(hz=220):
    return (.1*np.sin(2*np.pi*hz*np.arange(16000)/16000)).astype('<f4')

class Tests(unittest.TestCase):
    def test_independent_tone_and_noise(self):
        f=np.full(28,220.);v=np.ones(28,dtype=bool)
        x=tone();m,e=local_voicing.verify(x,f,v,.005)
        self.assertTrue(m.all())
        self.assertEqual(e[0]['interval'],[512,1536])
        self.assertGreater(e[0]['correlation'],.99)
        x=np.random.default_rng(42).normal(0,.1,16000)
        m,e=local_voicing.verify(x,f,v,.005)
        self.assertFalse(m.any())

    def test_no_new_pitch_and_zero_evidence(self):
        f=np.full(28,np.nan);v=np.zeros(28,dtype=bool)
        m,e=local_voicing.verify(tone(),f,v,0)
        self.assertFalse(m.any());self.assertEqual(e,[None]*28)

    def test_window_and_descriptor_recomputed(self):
        x=tone();x[:12000]=0
        with patch.object(vocal_frames,'pyin_frames',return_value=(np.full(28,220.),np.ones(28,dtype=bool))) as p:
            rows,d,pv,dv=vocal_frames.observe(x[:,None],16000,voicing_policy=local_voicing.POLICY)
        self.assertEqual(p.call_count,1);r=rows[0]
        self.assertEqual(r['raw_voiced_coverage'],1.)
        self.assertLess(r['voiced_coverage'],.5);self.assertFalse(pv[0]);self.assertFalse(dv[0])
        self.assertIsNone(r['f0']);self.assertIsNone(r['descriptor_support']);self.assertFalse(d.any())
        self.assertTrue(all(f['raw_valid'] for f in r['frames']))
        self.assertTrue(any(not f['valid'] for f in r['frames']))
        vocal_contour.summarize(rows)

    def test_actual_tone_and_default_compatibility(self):
        x=tone()[:,None]
        old,d,pv,dv=vocal_frames.observe(x,16000)
        new,e,q,w=vocal_frames.observe(x,16000,voicing_policy=local_voicing.POLICY)
        self.assertEqual(old[0]['f0'],new[0]['f0']);np.testing.assert_array_equal(d,e)
        np.testing.assert_array_equal(pv,q);np.testing.assert_array_equal(dv,w)
        self.assertNotIn('raw_valid',old[0]['frames'][0])
        self.assertTrue(all(f['valid']==f['raw_valid'] for f in new[0]['frames']))
        support=new[0]['descriptor_support']
        self.assertTrue(any(f['valid'] and [f['start_frame'],f['end_frame']]==support for f in new[0]['frames']))

    def test_absolute_support_and_silence(self):
        x=np.concatenate([np.zeros(16000,dtype='<f4'),tone()])[:,None]
        rows,d,pv,dv=vocal_frames.observe(x,16000,voicing_policy=local_voicing.POLICY)
        self.assertFalse(pv[0]);self.assertTrue(pv[1])
        self.assertTrue(all(f['local_voicing'] is None for f in rows[0]['frames']))
        for f in rows[1]['frames']:
            if f['raw_valid']:
                self.assertEqual(f['local_voicing']['interval'],[f['start_frame']+512,f['end_frame']-512])

    def test_invalid_policy_and_geometry(self):
        with self.assertRaises(ValueError):vocal_frames.observe(tone()[:,None],16000,voicing_policy='BAD')
        with self.assertRaises(ValueError):local_voicing.verify(tone(),np.ones(28),np.ones(28,dtype=bool),0)

if __name__=='__main__':unittest.main(verbosity=2)
