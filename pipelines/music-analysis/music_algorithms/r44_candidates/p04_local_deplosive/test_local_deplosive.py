import unittest
from unittest.mock import patch
import numpy as np
from local_deplosive import render,full_reference,SR

def tone(n=96000):
    t=np.arange(n)/SR
    return (.3*np.sin(2*np.pi*60*t)+.12*np.sin(2*np.pi*600*t)).astype(np.float32)

class Tests(unittest.TestCase):
    def test_neutral(self):
        x=tone(); self.assertTrue(np.array_equal(render(x,[]).audio,x)); self.assertTrue(np.array_equal(render(x,[(12000,24000)],0).audio,x))
    def test_geometry_and_support(self):
        x=tone(); old=x.copy(); r=render(x,[(12000,24000),(48000,60000)]); self.assertEqual(r.status,'RENDERED'); self.assertEqual(r.audio.shape,x.shape); self.assertEqual(r.audio.dtype,x.dtype); self.assertTrue(np.array_equal(old,x)); mask=np.ones(len(x),bool); mask[12000:24000]=False; mask[48000:60000]=False; self.assertTrue(np.array_equal(r.audio[mask],x[mask]))
    def test_endpoints(self):
        x=tone(); y=render(x,[(12000,24000)]).audio; self.assertEqual(x[12000],y[12000]); self.assertEqual(x[23999],y[23999])
    def test_fft_equivalence(self):
        x=tone(); spans=[(512,1472),(12000,24000),(94000,95488)]; a=render(x,spans).audio; b=full_reference(x,spans).audio; self.assertLessEqual(np.max(np.abs(a-b)),3e-8)
    def test_target(self):
        x=tone(); y=render(x,[(12000,36000)]).audio; a,b=14400,33600; t=np.arange(a,b)/SR
        def amp(z,f):return abs(np.sum(z[a:b]*np.exp(-2j*np.pi*f*t)))
        self.assertLess(20*np.log10(amp(y,60)/amp(x,60)),-10); self.assertLess(abs(20*np.log10(amp(y,600)/amp(x,600))),.01)
    def test_invalid_spans(self):
        x=tone()
        for s in [[(511,1500)],[(5000,5900)],[(10000,35000)],[(10000,12000),(11000,13000)],[(1.5,6000)],[(True,6000)],[(94000,96000)]]:
            with self.subTest(s=s),self.assertRaises(ValueError):render(x,s)
    def test_invalid_parameters(self):
        x=tone()
        for c,h in [(True,180),(19,180),(12,500),(float('nan'),180)]:
            with self.assertRaises(ValueError):render(x,[(12000,24000)],c,h)
    def test_invalid_pcm(self):
        for x in [np.ones(4096),np.ones(4096,np.float32)*2,np.full(4096,np.nan,np.float32),np.zeros((4096,2),np.float32)]:
            with self.assertRaises(ValueError):render(x,[])
    def test_atomic_range(self):
        x=tone(); spans=[(12000,24000),(36000,48000)]; calls=[np.zeros(12000),np.ones(12000)*10]
        with patch('local_deplosive.signal.fftconvolve',side_effect=calls):r=render(x,spans)
        self.assertEqual(r.status,'ABSTAIN'); self.assertTrue(np.array_equal(r.audio,x))
    def test_false_span_harms_bass(self):
        x=tone(); y=render(x,[(12000,36000)]).audio; self.assertGreater(np.sqrt(np.mean((x[14400:33600]-y[14400:33600])**2)),.1)
    def test_neutral_zeros(self):
        x=np.zeros(96000,np.float32); self.assertTrue(np.array_equal(render(x,[(12000,24000)]).audio,x))

if __name__=='__main__':unittest.main()
