import unittest
import numpy as np
from alignment import *

def tone(f,n=96000,a=.2,phase=0): return (a*np.sin(2*np.pi*f*np.arange(n)/SR+phase)).astype(np.float32)
def amp(x,f,sl=slice(None)):
    t=np.arange(len(x))[sl]/SR; return abs(2*np.mean(x[sl]*np.exp(-2j*np.pi*f*t)))
class Tests(unittest.TestCase):
    def test_contour(self):
        t=np.arange(96000)/SR; target=220+10*t; x=(.2*np.cos(2*np.pi*(225*t+5*t*t))).astype(np.float32); r=contour_correct(x,target); self.assertEqual(r.status,'RENDERED'); self.assertEqual(len(r.audio),len(x)); p=np.unwrap(np.angle(signal.hilbert(r.audio.astype(float)))); f=np.diff(p)*SR/(2*np.pi); self.assertLess(np.median(abs(f[4800:-4800]-target[:-1][4800:-4800])),.1)
    def test_contour_harmonic_refusal(self):
        x=tone(220)+tone(440,a=.1); r=contour_correct(x,np.full(len(x),220.)); self.assertEqual(r.status,'ABSTAIN'); np.testing.assert_array_equal(r.audio,x)
    def test_contour_shift_limit(self):
        x=tone(220); r=contour_correct(x,np.full(len(x),200.),max_cents=30); self.assertEqual(r.status,'ABSTAIN'); np.testing.assert_array_equal(r.audio,x)
    def test_target_invalid(self):
        with self.assertRaises(ValueError): contour_correct(tone(220),np.ones(10))
    def test_tilt(self):
        rng=np.random.default_rng(10); x=(rng.normal(size=96000)*.04).astype(np.float32); ref=signal.sosfilt(signal.butter(1,1000,fs=SR,output='sos'),x).astype(np.float32); r=reference_tilt(x,ref); self.assertEqual(r.status,'RENDERED'); f,p=signal.welch(r.audio,SR,nperseg=4096); _,q=signal.welch(x,SR,nperseg=4096); self.assertLess(p[(f>3000)&(f<4000)].sum()/q[(f>3000)&(f<4000)].sum(),.8)
    def test_tilt_identity(self):
        x=tone(220); np.testing.assert_array_equal(reference_tilt(x,x).audio,x)
    def test_tilt_sparse(self):
        x=tone(220); self.assertEqual(reference_tilt(x,tone(440)).status,'ABSTAIN')
    def test_delay_integer(self):
        x=tone(200); r=fractional_delay(x,8); np.testing.assert_array_equal(r.audio[8:],x[:-8]); self.assertFalse(np.any(r.audio[:8])); np.testing.assert_array_equal(fractional_delay(x,-8).audio[:-8],x[8:])
    def test_delay_fractional(self):
        x=tone(1000); y=fractional_delay(x,3.5).audio; expected=tone(1000,phase=-2*np.pi*1000*3.5/SR); self.assertLess(np.max(abs(y[100:-100]-expected[100:-100])),2e-5)
    def test_delay_identity(self):
        x=tone(220); np.testing.assert_array_equal(fractional_delay(x,0).audio,x)
    def test_compress_low_protection(self):
        x=tone(50,a=.5); a=sidechain_compress(x); b=sidechain_compress(x,highpass_hz=0); self.assertEqual(a.status,'IDENTITY'); self.assertLess(amp(b.audio,50,slice(48000,None)),.3)
    def test_compress_high(self):
        x=tone(1000,a=.5); r=sidechain_compress(x); self.assertLess(amp(r.audio,1000,slice(48000,None)),.3); self.assertTrue(np.all(abs(r.audio)<=abs(x)))
    def test_compress_neutral(self):
        x=tone(1000); np.testing.assert_array_equal(sidechain_compress(x,ratio=1).audio,x)
    def test_hum(self):
        x=tone(50)+tone(100,a=.1)+tone(733,a=.15); r=harmonic_hum(x); self.assertLess(amp(r.audio,50),.015); self.assertAlmostEqual(amp(r.audio,733),.15,places=5)
    def test_hum_same_frequency_harm(self):
        x=tone(100); r=harmonic_hum(x); self.assertLess(amp(r.audio,100),.015) # legitimate component also lost
    def test_composed_delay_hum(self):
        x=tone(50)+tone(733); a=harmonic_hum(x); b=fractional_delay(a.audio,1.5); self.assertEqual(b.status,'RENDERED'); self.assertLess(amp(b.audio,50,slice(200,-200)),.015); self.assertEqual(len(x),len(b.audio))
    def test_invalid(self):
        with self.assertRaises(ValueError): fractional_delay(np.ones(12000),1)
        with self.assertRaises(ValueError): harmonic_hum(tone(50),harmonics=True)
if __name__=='__main__': unittest.main()
