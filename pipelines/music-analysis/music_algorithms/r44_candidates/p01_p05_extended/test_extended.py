import unittest
import numpy as np
from scipy import signal,fft
from extended import *
from extended import _hampel_scalar,_hampel_median

def tone(f=200,n=48000,a=.2):return (a*np.sin(2*np.pi*f*np.arange(n)/SR)).astype(np.float32)
def rmse(a,b):return float(np.sqrt(np.mean((a.astype(float)-b.astype(float))**2)))
def amp(x,f):return abs(2*np.mean(x*np.exp(-2j*np.pi*f*np.arange(len(x))/SR)))
def noise(seed=29,n=48000,a=.04):return np.random.default_rng(seed).normal(0,a,n).astype(np.float32)
def db(a,b):return float(20*np.log10(max(a,1e-15)/max(b,1e-15)))
def harmonic(f=200):return sum(tone(f*k,a=.18/k) for k in range(1,5))
def resonator(seed=29):
    x=noise(seed);r=.97;w=2*np.pi*1200/SR;y=signal.lfilter([1],[1,-2*r*np.cos(w),r*r],x);return (y*.5/np.max(abs(y))).astype(np.float32)
def shape(x):
    f,p=signal.welch(x.astype(float),SR,nperseg=2048);d=10*np.log10(np.maximum(p,1e-12));d=ndimage.gaussian_filter1d(d,8);return d-np.median(d)
def ref_pair(seed=29):
    x=noise(seed,a=.08);r=signal.lfilter([1,-.4],[1,-.7],x).astype(np.float32);return x,r

def dct_fixture():
    s,e=24000,24064;n=e-s+1024;c=np.zeros(n);c[3]=3;c[9]=2;y=fft.idct(c,norm='ortho').astype(np.float32);x=np.zeros(48000,np.float32);x[s-512:e+512]=y;v=x.copy();v[s:e]=0;return x,v,s,e

class Tests(unittest.TestCase):
    def test_hps(self):
        for f in (125,200,320):
            x=harmonic(f);r=harmonic_product_f0(x);self.assertEqual(r.status,'OBSERVED');self.assertLess(abs(r.detail['f0']-f),1);np.testing.assert_array_equal(r.audio,x)
    def test_phase(self):
        for f in (217,220,226):
            r=partial_phase_frequency(tone(f));self.assertEqual(r.status,'OBSERVED');self.assertLess(abs(r.detail['frequency_hz']-f),.02)
    def test_epochs(self):
        x=tone();a=np.arange(240,47760,240);b=np.arange(240,47760,200);r=epoch_resynthesis(x,a,b,240);self.assertEqual(r.status,'RENDERED');self.assertEqual(len(r.audio),len(x));self.assertGreater(amp(r.audio[6000:42000],240),amp(r.audio[6000:42000],200))
    def test_lpc(self):
        x=resonator();r=lpc_pole_observe(x);self.assertEqual(r.status,'OBSERVED');self.assertLess(min(abs(np.array(r.detail['hz'])-1200)),100);np.testing.assert_array_equal(r.audio,x)
    def test_erb(self):
        x=tone(1000);r=erb_band_observe(x);i=np.argmax(r.detail['power']);self.assertLess(r.detail['edges'][i],1000);self.assertGreater(r.detail['edges'][i+1],1000);self.assertAlmostEqual(sum(r.detail['power']),.02,places=5)
    def test_reference(self):
        x,q=ref_pair();r=minimum_phase_reference(x,q);self.assertEqual(r.status,'RENDERED');self.assertLess(rmse(shape(r.audio),shape(q)),rmse(shape(x),shape(q)))
    def test_splice(self):
        x=tone();r=zero_crossing_splice(x,125,20);self.assertEqual(r.status,'OBSERVED');self.assertLessEqual(abs(r.detail['frame']-120),1);np.testing.assert_array_equal(r.audio,x)
    def test_lag(self):
        x=noise();q=np.r_[np.zeros(37,np.float32),x[:-37]];r=normalized_overlap_lag(q,x);self.assertEqual(r.status,'OBSERVED');self.assertEqual(r.detail['lag'],37)
    def test_ola(self):
        x=tone(100);r=fixed_ola_stretch(x,1.2);self.assertEqual(r.status,'RENDERED');self.assertEqual(len(r.audio),57600);self.assertGreater(np.std(r.audio),.06)
    def test_delay(self):
        for d in (-3.5,.5,5.25):
            x=tone(440);r=cubic_fractional_delay(x,d);q=(.2*np.sin(2*np.pi*440*(np.arange(len(x))-d)/SR)).astype(np.float32);self.assertLess(rmse(r.audio[20:-20],q[20:-20]),1e-6)
    def test_crossover(self):
        x=tone(100)+tone(5000);r=linkwitz_riley_equalize(x);self.assertAlmostEqual(db(amp(r.audio[4800:],100),.2),-6,delta=.01);self.assertAlmostEqual(db(amp(r.audio[4800:],5000),.2),0,delta=.03)
    def test_duck(self):
        x=tone(200)+tone(6000);r=multiband_sidechain_duck(x,tone(300,a=.4));self.assertAlmostEqual(db(amp(r.audio[4800:-4800],6000),.2),-6,delta=.01);self.assertAlmostEqual(db(amp(r.audio[4800:-4800],200),.2),0,delta=.01)
    def test_gate(self):
        x=tone(a=.01);x[:12000]=tone(n=12000,a=.4);r=hold_release_gate(x);np.testing.assert_array_equal(r.audio[12000:14400],x[12000:14400]);self.assertAlmostEqual(db(np.std(r.audio[-4800:]),np.std(x[-4800:])),-18,delta=.1)
    def test_compress(self):
        x=tone(a=.5);r=rms_lookahead_compress(x);self.assertAlmostEqual(db(np.std(r.audio[4800:43200]),1),-15.76,delta=.1)
    def test_allpass(self):
        x=np.column_stack([tone(6000)]*2);r=stereo_allpass_decorrelate(x);np.testing.assert_allclose(np.std(r.audio[4800:].astype(float),axis=0),np.std(x[4800:].astype(float),axis=0),atol=1e-7);self.assertLess(np.corrcoef(r.audio[4800:].T)[0,1],.8)
    def test_balance(self):
        x=np.column_stack([tone(100)+tone(5000)]*2);r=frequency_selective_balance(x,800,-6,-3);self.assertAlmostEqual(db(amp(r.audio[4800:-4800,1],100),.2),-6,delta=.02);self.assertAlmostEqual(db(amp(r.audio[4800:-4800,0],5000),.2),-3,delta=.02)
    def test_hampel(self):
        x=tone();x[15000]+=.6;r=hampel_evidence(x);self.assertIn(15000,r.detail['frames']);np.testing.assert_array_equal(r.audio,x)
    def test_dct(self):
        x,v,s,e=dct_fixture();r=sparse_dct_gap(v,s,e);self.assertLess(rmse(r.audio,x),rmse(v,x)*.1);np.testing.assert_array_equal(r.audio[:s],v[:s]);np.testing.assert_array_equal(r.audio[e:],v[e:])
    def test_median(self):
        x=tone(3000);r=frequency_median_suppress(x);self.assertLess(db(np.std(r.audio[4800:-4800]),np.std(x[4800:-4800])),-10)
    def test_median_mixture(self):
        x=noise(a=.03);v=x+tone(3000);r=frequency_median_suppress(v);self.assertLess(rmse(r.audio,x),.4*rmse(v,x))
    def test_model_mismatch(self):
        x,v,s,e=dct_fixture();q=x.copy();q[s:e]+=.2;self.assertGreater(rmse(sparse_dct_gap(v,s,e).audio,q),.007);self.assertLess(amp(fixed_ola_stretch(tone(220),1.2).audio[4800:-4800],220),.05);self.assertGreater(rmse(epoch_resynthesis(tone(),np.arange(240,47760,240),np.arange(300,47820,240)).audio,tone()),.1)
    def test_smooth(self):
        x=tone(150);v=x+noise();r=local_polynomial_smooth(v);self.assertLess(rmse(r.audio,x),rmse(v,x));self.assertEqual(len(r.audio),len(x))
    def test_observation_refusals(self):
        z=np.zeros(48000,np.float32);self.assertEqual(harmonic_product_f0(z).status,'ABSTAIN');self.assertEqual(partial_phase_frequency(z).status,'ABSTAIN');self.assertEqual(lpc_pole_observe(z).status,'ABSTAIN');self.assertEqual(zero_crossing_splice(z,100).status,'ABSTAIN');self.assertEqual(normalized_overlap_lag(z,z).status,'ABSTAIN')
    def test_kernel(self):
        v=noise(n=12013).astype(float);np.testing.assert_array_equal(_hampel_scalar(v,5),_hampel_median(v,5))
    def test_composition(self):
        x,v,s,e=dct_fixture();a=sparse_dct_gap(v,s,e);b=local_polynomial_smooth(a.audio);q=local_polynomial_smooth(x);self.assertEqual(b.status,'RENDERED');self.assertLess(rmse(b.audio,q.audio),rmse(local_polynomial_smooth(v).audio,q.audio)*.1)
    def test_invalid(self):
        with self.assertRaises(ValueError):local_polynomial_smooth(tone(),10)
        with self.assertRaises(ValueError):normalized_overlap_lag(tone(),tone(n=24000))
        with self.assertRaises(ValueError):sparse_dct_gap(tone(),0,2)
        with self.assertRaises(ValueError):epoch_resynthesis(tone(),[1000,1001,1000,2000],[1000,1100,1200,1300])
if __name__=='__main__':unittest.main()
