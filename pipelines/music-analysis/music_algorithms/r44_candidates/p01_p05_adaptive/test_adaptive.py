import unittest
import numpy as np
from adaptive import *
from adaptive import _gate_states, _block_rms, _block_rms_reference

def tone(f=440,n=96000,a=.2):return (a*np.sin(2*np.pi*f*np.arange(n)/SR)).astype(np.float32)
def rms(x):return float(np.sqrt(np.mean(np.asarray(x,dtype=float)**2)))
def freq(x):return np.argmax(abs(np.fft.rfft(x)))*SR/len(x)
class Tests(unittest.TestCase):
    def test_vibrato(self):
        x=tone();t=np.arange(200)/100; f=220*2**((30*np.sin(2*np.pi*5*t)+10*t)/1200);r=vibrato_observe(x,f,np.ones(200));self.assertEqual(r.status,'OBSERVED');self.assertAlmostEqual(r.detail['rate_hz'],5,places=5);self.assertAlmostEqual(r.detail['depth_cents'],30,places=5);np.testing.assert_array_equal(x,r.audio)
    def test_vibrato_refuses(self):
        x=tone();self.assertEqual(vibrato_observe(x,np.full(200,220.),np.ones(200)).status,'ABSTAIN');self.assertEqual(vibrato_observe(x,np.full(200,220.),np.zeros(200)).status,'ABSTAIN')
    def test_vibrato_ambiguity(self):
        x=tone();f=220*2**(25*np.sin(2*np.pi*4*np.arange(200)/100)/1200);self.assertEqual(vibrato_observe(x,f,np.ones(200)).status,'OBSERVED') # track may be fabricated or unwanted
    def test_drift(self):
        x=tone(1000);r=clock_drift_resample(x,2500);self.assertEqual(r.status,'RENDERED');self.assertEqual(len(r.audio),round(len(x)/1.0025));self.assertLess(abs(freq(r.audio)-1002.5),.5)
    def test_drift_resolution(self):
        x=tone();r=clock_drift_resample(x,1);self.assertEqual(r.status,'ABSTAIN');np.testing.assert_array_equal(x,r.audio)
    def test_width(self):
        a=tone(60);b=tone(3000);m=tone(900);x=np.column_stack((m+a+b,m-a-b)).astype(np.float32);r=bass_stereo_width(x,0);self.assertEqual(r.status,'RENDERED');np.testing.assert_allclose(r.audio.mean(1),x.mean(1),atol=6e-8);np.testing.assert_allclose((r.audio[3000:-3000,0]-r.audio[3000:-3000,1])/2,b[3000:-3000],atol=.003)
    def test_width_identity(self):
        x=np.column_stack((tone(),-tone()));np.testing.assert_array_equal(bass_stereo_width(x,1).audio,x)
    def test_width_harm(self):
        a=tone(60);x=np.column_stack((a,-a));r=bass_stereo_width(x,0);self.assertLess(rms(r.audio[3000:-3000]),.001)
    def test_gate(self):
        x=np.concatenate((tone(n=24000,a=.02),tone(n=24000,a=.3),tone(n=48000,a=.02)));r=hysteresis_gate(x);self.assertEqual(r.status,'RENDERED');self.assertLess(rms(r.audio[-12000:])/rms(x[-12000:]),.13);self.assertAlmostEqual(rms(r.audio[36000:47000]),rms(x[36000:47000]),places=5)
    def test_hold(self):
        np.testing.assert_array_equal(_gate_states([2,0,0,0,0,2],1,.5,2),[True,True,True,False,False,True])
    def test_gate_harm(self):
        x=tone(a=.02);self.assertLess(rms(hysteresis_gate(x).audio)/rms(x),.13)
    def test_wavelet(self):
        x=tone(150);noise=np.random.default_rng(12).normal(0,.06,len(x)).astype(np.float32);r=wavelet_shrink(x+noise,noise);self.assertEqual(r.status,'RENDERED');self.assertLess(rms(r.audio-x),rms(noise));self.assertEqual(len(r.audio),len(x))
    def test_wavelet_identity(self):
        x=tone(n=96003);np.testing.assert_array_equal(wavelet_shrink(x,x,0).audio,x)
    def test_wavelet_harm(self):
        x=tone(6000);r=wavelet_shrink(x,x,2);self.assertGreater(rms(r.audio-x),.05)
    def test_composition(self):
        x=tone(150);n=np.random.default_rng(3).normal(0,.04,len(x)).astype(np.float32);a=wavelet_shrink(x+n,n);b=clock_drift_resample(a.audio,2500);self.assertEqual(b.status,'RENDERED');self.assertEqual(len(b.audio),round(len(x)/1.0025));self.assertLess(abs(freq(b.audio)-150.375),.5)
    def test_block_rms_equivalence(self):
        for n in (12000,12001,480003):
            x=tone(n=n);np.testing.assert_array_equal(_block_rms(x,240),_block_rms_reference(x,240))
    def test_bounds(self):
        with self.assertRaises(ValueError):hysteresis_gate(tone(),close_db=-20)
        with self.assertRaises(ValueError):wavelet_shrink(tone(),tone(),levels=7)
        with self.assertRaises(ValueError):vibrato_observe(tone(),[220],[1])
if __name__=='__main__':unittest.main()
