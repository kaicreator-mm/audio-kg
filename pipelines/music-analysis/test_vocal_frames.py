import json
import unittest
from unittest.mock import patch
import librosa
import numpy as np
from music_algorithms import pitch, pitch_frames, vocal_frames as f


class SharedFramesTest(unittest.TestCase):
    def setUp(self):
        self.x = (.2*np.sin(2*np.pi*220*np.arange(16000)/16000)).astype('<f4')

    def test_original_aggregation_and_one_call(self):
        hz, v, _ = librosa.pyin(self.x, sr=16000, fmin=65, fmax=1200,
                                frame_length=2048, hop_length=512, center=False)
        m = v & np.isfinite(hz)
        expected = dict(f0=float(np.median(hz[m])), voiced_coverage=float(m.mean()))
        self.assertEqual(pitch.estimate_pyin(self.x,16000),expected)
        with patch.object(f,'pyin_frames',wraps=pitch_frames.pyin_frames) as p:
            rows, d, pv, dv = f.observe(self.x[:,None],16000)
        self.assertEqual(p.call_count,1)
        self.assertEqual({k:rows[0][k] for k in expected},expected)
        self.assertTrue(pv[0] and dv[0]); self.assertEqual(d.shape,(1,24))
        self.assertEqual(sum(z['valid'] for z in rows[0]['frames']),int(m.sum()))
        json.dumps(rows,allow_nan=False)

    def test_leading_silence(self):
        x = self.x.copy(); x[:4096]=0
        rows,d,pv,dv=f.observe(x[:,None],16000)
        self.assertTrue(pv[0] and dv[0]); self.assertGreater(np.linalg.norm(d),0)
        self.assertGreaterEqual(rows[0]['descriptor_support'][0],4096)

    def test_independent_masks(self):
        with patch.object(f,'select',return_value=(None,None)):
            rows,d,pv,dv=f.observe(self.x[:,None],16000)
        self.assertTrue(pv[0]); self.assertFalse(dv[0]); self.assertFalse(d.any())
        self.assertIsNone(rows[0]['descriptor_support'])

    def test_cancellation_and_two_seconds(self):
        x=np.concatenate([np.column_stack([self.x,-self.x]),np.column_stack([self.x,self.x])])
        with patch.object(f,'pyin_frames',wraps=pitch_frames.pyin_frames) as p:
            rows,d,pv,dv=f.observe(x,16000)
        self.assertEqual(p.call_count,1); self.assertEqual(pv.tolist(),[False,True])
        self.assertEqual(dv.tolist(),[False,True]); self.assertIsNone(rows[0]['f0'])
        self.assertTrue(all(z['f0_hz'] is None for z in rows[0]['frames']))
        self.assertEqual(rows[1]['frames'][0]['start_frame'],16000)
        self.assertGreaterEqual(rows[1]['descriptor_support'][0],16000)

    def test_native_clock(self):
        self.assertEqual(f.native_support([8192,10240],44100,88200,44100),[66679,72324])
        self.assertEqual(f.native_support([1,2],0,44100,44100),[2,6])
        self.assertIsNone(f.native_support(None,0,44100,44100))
        with self.assertRaises(ValueError): f.native_support([0,16001],0,44100,44100)
        with self.assertRaises(ValueError): f.native_support([0,512],0,44100,0)

    def test_invalid_window(self):
        with self.assertRaises(ValueError): f.observe(self.x[:-1,None],16000)
        with self.assertRaises(ValueError): f.observe(self.x[:,None],44100)

if __name__=='__main__': unittest.main(verbosity=2)
