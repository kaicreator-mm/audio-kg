import unittest
import numpy as np
from scipy import signal
from lpc_transfer import render

def pair(n=96000,seed=31):
    rng=np.random.default_rng(seed); e=rng.normal(size=n)
    def color(hz):
        a=[1,-2*.93*np.cos(2*np.pi*hz/48000),.93**2]; z=signal.lfilter([1],a,e);return (.2*z/np.max(abs(z))).astype(np.float32)
    return color(700),color(1700)

def metric(x,ref):
    def env(z):
        f,p=signal.welch(z,48000,nperseg=2048);d=10*np.log10(np.maximum(p[(f>=200)&(f<=6000)],1e-20));return d-d.mean()
    return float(np.sqrt(np.mean((env(x)-env(ref))**2)))

class TransferTests(unittest.TestCase):
    def test_improvement(self):
        x,r=pair();y=render(x,r);self.assertEqual(y.status,'RENDERED');self.assertLess(metric(y.audio,r),metric(x,r)*.55)
    def test_shape(self):
        x,r=pair();y=render(x,r);self.assertEqual(y.audio.shape,x.shape);self.assertEqual(y.audio.dtype,x.dtype);self.assertEqual(y.audio[0],x[0]);self.assertEqual(y.audio[-1],x[-1])
    def test_identity(self):
        x,_=pair();self.assertEqual(render(x,x).status,'IDENTITY');np.testing.assert_array_equal(render(x,x).audio,x)
    def test_silence(self):
        x,r=pair();y=render(x,np.zeros_like(r));self.assertEqual(y.status,'ABSTAIN');np.testing.assert_array_equal(y.audio,x)
    def test_zero_cap(self):
        x,r=pair();np.testing.assert_array_equal(render(x,r,cap_db=0).audio,x)
    def test_invalid(self):
        x,r=pair()
        with self.assertRaises(ValueError):render(x,r,order=25)
    def test_no_mutation(self):
        x,r=pair();a=x.copy();b=r.copy();render(x,r);np.testing.assert_array_equal(x,a);np.testing.assert_array_equal(r,b)
    def test_limited_gain(self):
        x,r=pair();y=render(x,r,cap_db=1);self.assertGreater(metric(y.audio,r),metric(render(x,r).audio,r))
    def test_mixed_timbre_negative(self):
        x,r=pair();mixed=np.r_[x[:48000],r[48000:]];y=render(mixed,r)
        self.assertGreater(metric(y.audio[48000:],r[48000:]),1.)
    def test_preopt_equivalence(self):
        from baseline_preopt import render as baseline
        x,r=pair();a=baseline(x,r);b=render(x,r);self.assertEqual(a.status,b.status);np.testing.assert_allclose(a.audio,b.audio,atol=1e-7,rtol=0)
