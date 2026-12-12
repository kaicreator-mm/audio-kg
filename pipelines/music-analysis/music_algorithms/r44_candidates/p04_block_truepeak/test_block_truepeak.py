import unittest
from unittest.mock import patch
import numpy as np
from block_truepeak import render, _meter, _block_peaks, _upsample, BLOCK, CHUNK

def tone(f=12000,amp=.99,phase=np.pi/4,n=48000):
    return (amp*np.sin(2*np.pi*f*np.arange(n)/48000+phase)).astype(np.float32)

class Tests(unittest.TestCase):
    def test_inter_sample(self):
        x=tone(); self.assertLess(np.max(abs(x)),10**(-2/20)); r=render(x,-2)
        self.assertEqual(r.status,'RENDERED');self.assertLessEqual(_meter(r.audio),10**(-2/20))
    def test_identity(self):
        x=tone(440,.1);r=render(x);self.assertEqual(r.status,'IDENTITY');np.testing.assert_array_equal(x,r.audio)
    def test_silence(self):
        x=np.zeros(240,np.float32);self.assertEqual(render(x).status,'IDENTITY')
    def test_link(self):
        x=tone();z=np.stack([x,x*.2],axis=1);r=render(z,-3);self.assertEqual(r.status,'RENDERED');np.testing.assert_allclose(r.audio[:,1],r.audio[:,0]*.2,atol=4e-8)
    def test_input_immutable(self):
        x=tone();b=x.tobytes();render(x,-4);self.assertEqual(x.tobytes(),b)
    def test_odd_length(self):
        x=tone(n=31417);r=render(x,-3);self.assertEqual(r.status,'RENDERED');self.assertEqual(r.audio.shape,x.shape)
    def test_chunk_meter_exact(self):
        x=np.random.default_rng(6).uniform(-.8,.8,CHUNK+173).astype(np.float32)
        self.assertAlmostEqual(_meter(x),float(np.max(abs(_upsample(x,16)))),places=13)
        np.testing.assert_array_equal(_block_peaks(x),_block_peaks(x,CHUNK*2))
    def test_chunk_render_exact(self):
        x=tone(n=CHUNK*2+13);a=render(x,-3);b=render(x,-3,_chunk=CHUNK*4);self.assertEqual(a.status,'RENDERED');np.testing.assert_array_equal(a.audio,b.audio)
    def test_local_protection(self):
        x=tone(440,.1);x[10000:11000]=tone(n=1000);r=render(x,-4);self.assertEqual(r.status,'RENDERED');np.testing.assert_array_equal(x[20000:],r.audio[20000:])
        self.assertLess(np.linalg.norm(r.audio[9900:10000]),np.linalg.norm(x[9900:10000])) # intentional neighbor attenuation
    def test_guard_atomic(self):
        x=tone();with_mock=patch('block_truepeak._meter',side_effect=[1.,1.]);
        with with_mock: r=render(x,-3)
        self.assertEqual(r.status,'ABSTAIN');np.testing.assert_array_equal(r.audio,x)
    def test_bad_inputs(self):
        for x in [np.zeros(239,np.float32),np.zeros(240),np.full(240,np.nan,np.float32),np.full(240,2,np.float32),np.zeros((240,3),np.float32)]:
            with self.assertRaises(ValueError):render(x)
        for v in [True,np.nan,-13,1]:
            with self.assertRaises(ValueError):render(tone(),v)
if __name__=='__main__':unittest.main()
