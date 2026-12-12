import unittest
import numpy as np
from scipy import signal
from workflow import *
from workflow import _noise_profile

def tone(hz=440,n=48000,amp=.2): return (amp*np.sin(2*np.pi*hz*np.arange(n)/SR)).astype(np.float32)
def colored(seed=12):
    rng=np.random.default_rng(seed);x=rng.normal(0,.05,96000);y=signal.lfilter([1],[1,-.65],x);return x.astype(np.float32),y.astype(np.float32)
def band_shape(z):
    f,p=signal.welch(z.astype(float),SR,nperseg=4096,noverlap=2048,detrend=False)
    v=np.array([10*np.log10(p[(f>=b/np.sqrt(2))&(f<b*np.sqrt(2))].sum()) for b in [125,250,500,1000,2000,4000,8000]])
    return v-v.mean()
class WorkflowTests(unittest.TestCase):
    def test_notes(self):
        x=tone();h=np.r_[np.full(40,440.),np.full(20,0.),np.full(40,493.883)];r=note_runs(x,h,np.ones(100));self.assertEqual([s['midi'] for s in r.detail['spans']],[69,71]);self.assertEqual(r.detail['spans'][1]['start'],28800);np.testing.assert_array_equal(r.audio,x)
    def test_short_and_confidence(self):
        x=tone();h=np.full(100,440.);c=np.zeros(100);c[:4]=1;c[10:20]=1;self.assertEqual(len(note_runs(x,h,c).detail['spans']),1)
    def test_note_bad(self):
        with self.assertRaises(ValueError):note_runs(tone(),[440],[1])
    def test_band(self):
        x,y=colored();r=reference_band_match(x,y);self.assertEqual(r.status,'RENDERED');self.assertEqual(r.audio.shape,x.shape);self.assertLess(np.linalg.norm(band_shape(r.audio)-band_shape(y)),np.linalg.norm(band_shape(x)-band_shape(y))*.3)
        self.assertGreater(r.detail['band_db'][0],r.detail['band_db'][-1])
    def test_band_level_identity(self):
        x,_=colored();r=reference_band_match(x,x*.5);self.assertEqual(r.status,'IDENTITY');np.testing.assert_array_equal(r.audio,x)
    def test_band_sparse(self):self.assertEqual(reference_band_match(tone(),tone(220)).status,'ABSTAIN')
    def test_map(self):
        x=tone();r=varispeed_map(x,[(0,0),(24000,28799),(47999,47999)]);self.assertEqual(r.status,'RENDERED');self.assertEqual(len(r.audio),len(x));self.assertAlmostEqual(r.detail['slopes'][0],28799/24000);z=r.audio[4000:20000];hz=np.argmax(np.abs(np.fft.rfft(z)))*SR/len(z);self.assertLess(abs(hz-528),3.1)
    def test_map_refusal(self):
        x=tone();r=varispeed_map(x,[(0,0),(24000,10000),(47999,47999)]);self.assertEqual(r.status,'ABSTAIN');np.testing.assert_array_equal(r.audio,x)
    def test_map_identity(self):
        x=tone();np.testing.assert_array_equal(varispeed_map(x,[(0,0),(47999,47999)]).audio,x)
    def test_transient(self):
        x=tone();x[:12000]=0;r=transient_shape(x,-6);self.assertEqual(r.status,'RENDERED');np.testing.assert_array_equal(r.audio[:12000],x[:12000]);self.assertLess(np.max(abs(r.audio[12000:12500])),np.max(abs(x[12000:12500]))*.85);self.assertLess(np.max(abs(r.audio[-1000:]-x[-1000:])),.004)
    def test_transient_identity(self):
        x=tone();np.testing.assert_array_equal(transient_shape(x,0).audio,x)
    def test_transient_overflow(self):
        x=tone(440,amp=.98);r=transient_shape(x,12);self.assertEqual(r.status,'ABSTAIN');np.testing.assert_array_equal(r.audio,x)
    def test_subtraction(self):
        clean=tone();rng=np.random.default_rng(3);n=rng.normal(0,.05,len(clean)).astype(np.float32);x=clean+n;r=spectral_subtract(x,rng.normal(0,.05,len(x)).astype(np.float32));self.assertEqual(r.status,'RENDERED');self.assertLess(np.mean((r.audio-clean)**2),np.mean(n*n)*.4)
    def test_subtraction_neutral(self):
        x=tone();np.testing.assert_array_equal(spectral_subtract(x,np.zeros_like(x)).audio,x)
    def test_profile_equivalence(self):
        for n in (12000,48000,48001):
            z=np.random.default_rng(n).normal(0,.05,n).astype(np.float32)
            _,_,b=signal.stft(z.astype(float),fs=SR,nperseg=1024,noverlap=768,window='hann',boundary='zeros',padded=True)
            np.testing.assert_allclose(_noise_profile(z),np.mean(np.abs(b[:,2:-2])**2,axis=1),rtol=1e-12,atol=1e-20)
    def test_reference_contamination(self):
        x=tone();r=spectral_subtract(x,x);self.assertGreater(np.mean((r.audio-x)**2),.005)
    def test_note_off_grid(self):
        x=tone();r=note_runs(x,np.full(100,440*2**(.5/12)),np.ones(100));self.assertEqual(r.detail['spans'],[])
    def test_bad_input(self):
        with self.assertRaises(ValueError):transient_shape(tone().astype(float))
    def test_composition(self):
        x=tone();rng=np.random.default_rng(3);n=rng.normal(0,.05,len(x)).astype(np.float32);a=spectral_subtract(x+n,n);b=transient_shape(a.audio,-3);self.assertEqual(b.status,'RENDERED');self.assertEqual(len(b.audio),len(x));self.assertLess(np.mean((b.audio-x)**2),np.mean(n*n))
if __name__=='__main__':unittest.main()
