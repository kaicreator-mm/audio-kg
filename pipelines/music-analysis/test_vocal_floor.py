"""Negative PCM16 floor control: scoped policy, not a singer quality test."""
import hashlib
from pathlib import Path
import unittest
import wave
import sys
from unittest.mock import patch
import numpy as np
from music_algorithms import vocal_frames, resampling

FLOOR=1/32768

class FloorTest(unittest.TestCase):
    def test_one_lsb_noise_abstains_without_pyin(self):
        rng=np.random.default_rng(2026)
        x=rng.integers(-1,2,size=(16000,1)).astype('<f4')/32768
        with patch.object(vocal_frames,'pyin_frames',side_effect=AssertionError('unexpected DSP')):
            rows,d,pv,dv=vocal_frames.observe(x,16000,minimum_rms=FLOOR)
        self.assertEqual(rows[0]['reason'],'BELOW_MINIMUM_RMS')
        self.assertFalse(pv.any());self.assertFalse(dv.any());self.assertFalse(d.any())
        self.assertTrue(all(f['f0_hz'] is None for f in rows[0]['frames']))

    def test_real_tone_above_floor(self):
        x=(.01*np.sin(2*np.pi*220*np.arange(16000)/16000)).astype('<f4')[:,None]
        rows,d,pv,dv=vocal_frames.observe(x,16000,minimum_rms=FLOOR)
        self.assertTrue(pv[0] and dv[0]);self.assertLess(abs(rows[0]['f0']-220),5)
        # Default does not force a PCM16-specific floor on higher precision inputs.
        self.assertEqual(vocal_frames.observe(x,16000)[0][0]['f0'],rows[0]['f0'])

    def test_invalid_floor(self):
        for f in [-1,float('nan'),2,True]:
            with self.assertRaises(ValueError):
                vocal_frames.observe(np.zeros((16000,1),dtype='<f4'),16000,minimum_rms=f)

def fixture_control(path):
    raw=Path(path).read_bytes()
    assert hashlib.sha256(raw).hexdigest()=="8fb010be133e006d39d665eee964f6ffc39fc2379947ca8f3c9f1870f04076d3"
    with wave.open(str(path),'rb') as w:
        assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(1,2,44100,88200)
        q=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2')
    assert np.array_equal(np.unique(q),[-1,0,1])
    x,_=resampling.resample_pcm(q.astype('<f4')[:,None]/32768,44100,16000)
    with patch.object(vocal_frames,'pyin_frames',side_effect=AssertionError('unexpected DSP')):
        rows,d,pv,dv=vocal_frames.observe(x,16000,minimum_rms=FLOOR)
    assert not pv.any() and not dv.any() and not d.any()
    assert all(r['reason']=='BELOW_MINIMUM_RMS' for r in rows)
    print('FIXTURE_NEGATIVE',len(rows),'windows', 'max_abs_pcm16',int(np.max(abs(q))), 'floor',FLOOR,flush=True)

if __name__=='__main__':
    if len(sys.argv)==2:
        fixture_control(sys.argv.pop())
    unittest.main(verbosity=2)
