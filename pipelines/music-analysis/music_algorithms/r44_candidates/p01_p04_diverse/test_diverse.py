import unittest
import numpy as np
from scipy import signal
from diverse import *

def tone(f,n=96000,a=.2):return (a*np.sin(2*np.pi*f*np.arange(n)/SR)).astype(np.float32)
def rms(x):return np.sqrt(np.mean(x.astype(float)**2))
def db(x,y):return 20*np.log10(rms(x)/rms(y))
class Tests(unittest.TestCase):
    def test_harmonics(self):
        x=tone(200)+tone(400,a=.1); y=harmonic_expression(x,200,20,5,2); self.assertEqual(y.status,'RENDERED'); self.assertGreater(rms(y.audio-x),.01);self.assertEqual(len(x),len(y.audio)); self.assertEqual(x[0],y.audio[0])
    def test_expression_noise(self):
        x=np.random.default_rng(1).normal(0,.1,96000).astype(np.float32);r=harmonic_expression(x,200,20,5);self.assertEqual(r.status,'ABSTAIN');np.testing.assert_array_equal(x,r.audio)
    def test_expression_neutral(self):
        x=tone(220);np.testing.assert_array_equal(x,harmonic_expression(x,220,0,5).audio)
    def test_lpc_identity(self):
        x=tone(200);np.testing.assert_array_equal(x,lpc_formant_warp(x,200,1).audio)
    def test_lpc_noise(self):
        x=np.random.default_rng(2).normal(0,.1,48000).astype(np.float32);self.assertEqual(lpc_formant_warp(x,200,1.1).status,'ABSTAIN')
    def test_lpc_harmonic(self):
        x=sum(tone(120*k,a=.04*np.exp(-((120*k-1200)/600)**2)) for k in range(1,26)); r=lpc_formant_warp(x,120,1.1);self.assertEqual(r.status,'RENDERED'); self.assertGreater(rms(r.audio-x),.001)
    def test_pv_length(self):
        x=tone(220);r=locked_phase_vocoder(x,1.1);self.assertEqual(r.status,'RENDERED');self.assertEqual(len(r.audio),105600); f=np.argmax(abs(np.fft.rfft(r.audio[12000:-12000]*np.hanning(len(r.audio)-24000))))*SR/(len(r.audio)-24000);self.assertLess(abs(f-220),1)
    def test_pv_silence(self):
        x=np.zeros(24000,np.float32);r=locked_phase_vocoder(x,.8);self.assertEqual(r.status,'RENDERED');self.assertEqual(len(r.audio),19200);self.assertFalse(r.audio.any())
    def test_pv_identity(self):
        x=tone(440);np.testing.assert_array_equal(x,locked_phase_vocoder(x,1).audio)
    def test_minimum_phase_gain(self):
        x=tone(1000);y=minimum_phase_eq(x,1000,1,6);self.assertEqual(y.status,'RENDERED');self.assertLess(abs(db(y.audio[12000:],x[12000:])-6),.01)
    def test_minimum_phase_impulse(self):
        x=np.zeros(48000,np.float32);x[12000]=.2;y=minimum_phase_eq(x,1000,1,6).audio;self.assertLess(np.max(abs(y[:12000])),1e-12)
    def test_minimum_phase_identity(self):
        x=tone(1000);np.testing.assert_array_equal(x,minimum_phase_eq(x,1000,1,0).audio)
    def test_dynamic_target(self):
        x=tone(2000,a=.5);r=causal_dynamic_eq(x,2000,1,-30,4);self.assertEqual(r.status,'RENDERED');self.assertLess(db(r.audio[48000:],x[48000:]),-10)
    def test_dynamic_identity(self):
        x=tone(2000,a=.001);np.testing.assert_array_equal(x,causal_dynamic_eq(x,2000,1,-30,4).audio)
    def test_dynamic_causal(self):
        x=np.zeros(48000,np.float32);x[12000:24000]=tone(2000,12000,.5);r=causal_dynamic_eq(x,2000,1,-30,4);np.testing.assert_array_equal(x[:12000],r.audio[:12000])
    def test_pv_not_transient_safe(self):
        x=np.zeros(96000,np.float32);x[48000]=.5;y=locked_phase_vocoder(x,1.1);self.assertEqual(y.status,'RENDERED');self.assertNotEqual(np.argmax(abs(y.audio)),52800)
    def test_dynamic_adjacent_gain_negative(self):
        x=tone(1000,a=.4)+tone(200,a=.08);y=causal_dynamic_eq(x,1000,1,-30,4).audio[48000:];t=np.arange(len(y))/SR;carrier=np.exp(-2j*np.pi*200*t);self.assertGreater(abs(np.mean(y*carrier)),abs(np.mean(x[48000:]*carrier)))
    def test_invalid(self):
        x=tone(200);self.assertRaises(ValueError,harmonic_expression,x,0,20,5);self.assertRaises(ValueError,lpc_formant_warp,x,200,1.2);self.assertRaises(ValueError,locked_phase_vocoder,x,2);self.assertRaises(ValueError,minimum_phase_eq,x,1000,0,6);self.assertRaises(ValueError,causal_dynamic_eq,x,2000,1,-30,0)
if __name__=='__main__':unittest.main()
