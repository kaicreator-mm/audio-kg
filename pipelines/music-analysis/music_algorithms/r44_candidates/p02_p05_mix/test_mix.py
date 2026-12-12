import unittest
import numpy as np
from scipy import signal
from mix import *
from mix import _fit_hum,_fit_hum_reference

def tone(hz,amp=.2,n=48000):return (amp*np.sin(2*np.pi*hz*np.arange(n)/SR)).astype(np.float32)
def noise(seed=1,n=96000):return np.random.default_rng(seed).normal(0,.07,n).astype(np.float32)
def colored(seed=1):
    x=noise(seed); ref=signal.lfilter([1,.65],[1],x).astype(np.float32);return x,ref

def shape(x,y):
    p=signal.welch(x.astype(float),fs=SR,nperseg=2048,detrend=False)[1];q=signal.welch(y.astype(float),fs=SR,nperseg=2048,detrend=False)[1]; d=10*np.log10(p[4:-4]/q[4:-4]);return float(np.std(d))
def delayed(seed=1,d=3.25):
    b=signal.sosfiltfilt(signal.butter(4,[500,7500],btype='bandpass',fs=SR,output='sos'),noise(seed)).astype(np.float32); f=np.fft.rfftfreq(len(b));a=np.fft.irfft(np.fft.rfft(b)*np.exp(-2j*np.pi*f*d),n=len(b)).astype(np.float32);return a,b

def rms(x):return float(np.sqrt(np.mean(x.astype(float)**2)))
def hum_case(seed=1,hz=50):
    t=np.arange(96000)/SR;h=(.12*(1+.7*np.sin(2*np.pi*.8*t))*np.sin(2*np.pi*hz*t)).astype(np.float32);clean=tone(733,.1,len(t));return (h+clean).astype(np.float32),clean

class MixTests(unittest.TestCase):
    def test_cepstral(self):
        x,ref=colored();r=cepstral_reference_match(x,ref);self.assertEqual(r.status,'RENDERED');self.assertLess(shape(r.audio,ref),shape(x,ref)*.5);self.assertEqual(r.audio.shape,x.shape)
    def test_sparse_refusal(self):
        x=tone(440);r=cepstral_reference_match(x,x);self.assertEqual(r.status,'ABSTAIN');np.testing.assert_array_equal(r.audio,x)
    def test_alignment(self):
        for d in [-17.4,3.25,40.6]:
            x,b=delayed(d=d);r=phase_slope_align(x,b);self.assertEqual(r.status,'RENDERED',r.detail);self.assertAlmostEqual(r.detail['delay_frames'],d,places=2);self.assertLess(rms((r.audio-b)[200:-200]),rms((x-b)[200:-200])*.03)
    def test_unrelated(self):
        x,b=delayed();r=phase_slope_align(x,noise(32));self.assertEqual(r.status,'ABSTAIN');np.testing.assert_array_equal(r.audio,x)
    def test_narrow_alignment(self):
        x=tone(440);r=phase_slope_align(x,x);self.assertEqual(r.status,'ABSTAIN')
    def test_parallel(self):
        x=tone(1000,.5);a=parallel_compress(x,mix=1);b=parallel_compress(x,mix=.5);np.testing.assert_allclose(b.audio,(a.audio+x)/2,atol=6e-8);self.assertLess(rms(a.audio[-12000:]),rms(b.audio[-12000:]));self.assertLess(rms(b.audio[-12000:]),rms(x[-12000:]))
    def test_parallel_neutral(self):
        x=tone(440);r=parallel_compress(x,mix=0);self.assertEqual(r.status,'IDENTITY');np.testing.assert_array_equal(r.audio,x)
    def test_upward(self):
        x=tone(1000,.01);r=upward_compress(x);self.assertEqual(r.status,'RENDERED');self.assertGreater(rms(r.audio[-12000:])/rms(x[-12000:]),2.)
    def test_upward_floor(self):
        x=np.zeros(48000,np.float32);r=upward_compress(x);np.testing.assert_array_equal(x,r.audio)
    def test_upward_loud(self):
        x=tone(1000,.5);r=upward_compress(x);np.testing.assert_array_equal(x[-12000:],r.audio[-12000:])
    def test_hum(self):
        for f in [50,55,60]:
            x,c=hum_case(hz=f);r=local_hum(x,f);self.assertEqual(r.status,'RENDERED');self.assertLess(rms((r.audio-c)[4800:-4800]),rms((x-c)[4800:-4800])*.3)
    def test_wanted_hum_loss(self):
        x=tone(50);r=local_hum(x);self.assertLess(rms(r.audio[4800:-4800]),rms(x[4800:-4800])*.1)
    def test_projection_equivalence(self):
        rng=np.random.default_rng(5);a=rng.normal(size=(12,4800));t=np.arange(4800)/SR; b=np.column_stack((np.sin(2*np.pi*50*t),np.cos(2*np.pi*50*t)));np.testing.assert_allclose(_fit_hum(a,b),_fit_hum_reference(a,b),atol=1e-12)
    def test_composition(self):
        x,c=hum_case();a=local_hum(x);b=parallel_compress(a.audio,threshold_db=-30);target=parallel_compress(c,threshold_db=-30);self.assertEqual(b.status,'RENDERED');self.assertLess(b.detail['min_gain'],.9);self.assertEqual(b.audio.shape,x.shape);self.assertLess(rms((b.audio-target.audio)[4800:-4800]),rms((x-c)[4800:-4800])*.3)
    def test_noise_boost(self):
        x=(noise(n=48000)*.1).astype(np.float32);r=upward_compress(x);self.assertGreater(rms(r.audio[-12000:]),2*rms(x[-12000:]))
    def test_invalid(self):
        x=tone(440)
        for fn,args in [(cepstral_reference_match,(x,x,0)),(phase_slope_align,(x,x[:12000])),(parallel_compress,(x,-24,4,2)),(upward_compress,(x,-24,2,-40)),(local_hum,(x,50,0))]:
            with self.assertRaises(ValueError):fn(*args)
    def test_source_immutable(self):
        x=tone(440);a=x.copy();parallel_compress(x);upward_compress(x);local_hum(x);np.testing.assert_array_equal(x,a)
if __name__=='__main__':unittest.main()
