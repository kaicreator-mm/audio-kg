import unittest
import numpy as np
from scipy import signal,fft
from composition import *

def tone(f=220,n=48000,a=.2): return (a*np.sin(2*np.pi*f*np.arange(n)/SR)).astype(np.float32)
def freq(x):
    z=x[4800:-4800]; p=np.abs(fft.rfft(z*np.hanning(len(z)))); k=int(np.argmax(p)); a,b,c=np.log(np.maximum(p[k-1:k+2],1e-30)); return (k+.5*(a-c)/(a-2*b+c))*SR/len(z)
def mse(a,b): return float(np.mean((a.astype(float)-b.astype(float))**2))
class Tests(unittest.TestCase):
    def test_harmonic_pitch(self):
        for f in (110,220,330):
            for cents in (-200,200):
                x=tone(f)+tone(2*f,a=.06); r=harmonic_pitch(x,f,cents); self.assertEqual(r.status,'RENDERED'); self.assertEqual(len(r.audio),len(x)); self.assertLess(abs(1200*np.log2(freq(r.audio)/(f*2**(cents/1200)))),1)
    def test_harmonic_noise(self):
        x=np.random.default_rng(1).normal(0,.1,48000).astype(np.float32); r=harmonic_pitch(x,220,100); self.assertEqual(r.status,'ABSTAIN'); np.testing.assert_array_equal(r.audio,x)
    def test_harmonic_identity(self):
        x=tone(); np.testing.assert_array_equal(harmonic_pitch(x,220,0).audio,x)
    def test_harmonic_am_refusal(self):
        x=tone()*np.linspace(.1,1,48000,dtype=np.float32); self.assertEqual(harmonic_pitch(x,220,100).status,'ABSTAIN')
    def test_timbre(self):
        rng=np.random.default_rng(4); n=rng.normal(0,.06,96000); lo=signal.sosfilt(signal.butter(2,1000,fs=SR,output='sos'),n); hi=signal.sosfilt(signal.butter(2,2500,btype='highpass',fs=SR,output='sos'),n); x=(lo+hi).astype(np.float32); ref=np.r_[lo[:48000]+.4*hi[:48000],.4*lo[48000:]+hi[48000:]].astype(np.float32); r=aligned_timbre(x,ref); self.assertEqual(r.status,'RENDERED'); self.assertLess(mse(r.audio,ref),mse(x,ref))
    def test_timbre_identity(self):
        x=tone(); np.testing.assert_array_equal(aligned_timbre(x,x).audio,x)
    def test_timbre_low_support(self):
        x=tone(); r=aligned_timbre(x,np.zeros_like(x)); self.assertEqual(r.status,'ABSTAIN'); np.testing.assert_array_equal(r.audio,x)
    def test_silence_geometry(self):
        a=tone(n=18000); b=tone(330,n=18000); x=np.r_[a,np.zeros(12000,np.float32),b]; r=redistribute_silence(x,[(18000,30000,6000)]); self.assertEqual(r.status,'RENDERED'); np.testing.assert_array_equal(r.audio,np.r_[a,np.zeros(6000,np.float32),b])
    def test_silence_bad_mask(self):
        x=tone(); r=redistribute_silence(x,[(1000,2000,500)]); self.assertEqual(r.status,'ABSTAIN'); np.testing.assert_array_equal(r.audio,x)
    def test_silence_bounds(self):
        x=np.zeros(48000,np.float32); self.assertEqual(redistribute_silence(x,[(0,48000,0)]).status,'ABSTAIN'); self.assertRaises(ValueError,redistribute_silence,x,[(0,100,5)])
    def test_peak(self):
        t=np.arange(48000)/SR; x=(.99*np.sin(2*np.pi*12000*t+np.pi/4)).astype(np.float32); r=uniform_peak_cap(x,-3); self.assertEqual(r.status,'RENDERED'); self.assertLessEqual(np.max(np.abs(signal.resample_poly(r.audio.astype(float),16,1,window=('kaiser',12)))),10**(-3/20)); self.assertLess(np.std(r.audio[x!=0]/x[x!=0]),1e-6)
    def test_peak_identity(self):
        x=tone(); np.testing.assert_array_equal(uniform_peak_cap(x).audio,x)
    def test_wiener(self):
        rng=np.random.default_rng(2); x=tone(); n=rng.normal(0,.08,len(x)).astype(np.float32); r=decision_wiener(x+n,rng.normal(0,.08,len(x)).astype(np.float32)); self.assertEqual(r.status,'RENDERED'); self.assertLess(mse(r.audio,x),mse(x+n,x))
    def test_wiener_neutral(self):
        x=tone(); np.testing.assert_array_equal(decision_wiener(x,np.zeros_like(x)).audio,x)
    def test_wrong_timbre_reference_harm(self):
        rng=np.random.default_rng(4); n=rng.normal(0,.06,96000); lo=signal.sosfilt(signal.butter(2,1000,fs=SR,output='sos'),n); hi=signal.sosfilt(signal.butter(2,2500,btype='highpass',fs=SR,output='sos'),n); x=(lo+hi).astype(np.float32); ref=np.r_[lo[:48000]+.4*hi[:48000],.4*lo[48000:]+hi[48000:]].astype(np.float32); r=aligned_timbre(x,ref[::-1].copy()); self.assertEqual(r.status,'RENDERED'); self.assertGreater(mse(r.audio,ref),mse(x,ref))
    def test_contaminated_noise_reference_harm(self):
        rng=np.random.default_rng(2); x=tone(); n=rng.normal(0,.08,len(x)).astype(np.float32); ref=rng.normal(0,.08,len(x)).astype(np.float32); r=decision_wiener(x+n,x+ref); self.assertGreater(mse(r.audio,x),mse(x+n,x))
    def test_composed_pitch_cap(self):
        x=tone(a=.8); r=harmonic_pitch(x,220,200); self.assertEqual(r.status,'RENDERED'); y=uniform_peak_cap(r.audio,-6); self.assertEqual(y.status,'RENDERED'); self.assertEqual(len(y.audio),len(x)); self.assertLess(abs(1200*np.log2(freq(y.audio)/(220*2**(200/1200)))),1); self.assertLessEqual(np.max(np.abs(signal.resample_poly(y.audio.astype(float),16,1,window=('kaiser',12)))),10**(-6/20))
    def test_bad_inputs(self):
        x=tone(); self.assertRaises(ValueError,harmonic_pitch,x,0,100); self.assertRaises(ValueError,uniform_peak_cap,x.astype(float)); self.assertRaises(ValueError,aligned_timbre,x,x[:-1]); self.assertRaises(ValueError,decision_wiener,x,x,alpha=1)
if __name__=='__main__': unittest.main()
