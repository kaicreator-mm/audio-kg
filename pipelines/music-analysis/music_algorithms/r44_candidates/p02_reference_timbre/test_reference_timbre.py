import unittest
import numpy as np
from reference_timbre import SR,render


def harmonic(f0=200, tilt=0., seconds=1., scale=.3, phase=0.):
    t=np.arange(round(seconds*SR))/SR
    h=np.arange(1,int(6000/f0)+1); f=h*f0
    a=np.exp(-f/6500)*(1+.9*np.exp(-((f-1200)/420)**2))*10**(tilt*(f-2500)/2500/20)
    a*=scale/a.sum()
    return (np.sin(2*np.pi*f[:,None]*t+phase*h[:,None])*a[:,None]).sum(axis=0).astype(np.float32)


def score(x, f0, target_tilt):
    # Independent full-second central tone projection, not renderer's profile.
    f=np.arange(np.ceil(300/f0),np.floor(5000/f0)+1)*f0
    t=np.arange(len(x))/SR; keep=(t>=.1)&(t<.9); t=t[keep]; z=x[keep].astype(float)
    a=np.array([abs(np.dot(z,np.exp(-2j*np.pi*hz*t))) for hz in f])
    target=np.exp(-f/6500)*(1+.9*np.exp(-((f-1200)/420)**2))*10**(target_tilt*(f-2500)/2500/20)
    d=20*np.log10(a/target); d-=d.mean()
    return float(np.sqrt(np.mean(d*d)))

class Tests(unittest.TestCase):
    def test_restore_same_f0(self):
        x=harmonic(200,-6); r=render(x,harmonic(200,0),200,200)
        self.assertEqual(r.status,'RENDERED'); self.assertLess(score(r.audio,200,0),.15)
    def test_different_f0(self):
        x=harmonic(200,6); r=render(x,harmonic(160,0),200,160)
        self.assertEqual(r.status,'RENDERED'); self.assertLess(score(r.audio,200,0),.3)
    def test_level_identity(self):
        x=harmonic(); r=render(x,x*.4,200,200)
        self.assertEqual(r.status,'IDENTITY'); np.testing.assert_array_equal(r.audio,x)
    def test_silence(self):
        x=np.zeros(SR,np.float32); r=render(x,harmonic(),200,200)
        self.assertEqual(r.status,'ABSTAIN'); np.testing.assert_array_equal(r.audio,x)
    def test_noise_reference(self):
        x=harmonic(); ref=np.random.default_rng(17).normal(0,.1,SR).astype(np.float32)
        r=render(x,ref,200,200); self.assertEqual(r.status,'ABSTAIN'); np.testing.assert_array_equal(r.audio,x)
    def test_sparse_harmonics(self):
        x=(.1*np.sin(2*np.pi*200*np.arange(SR)/SR)).astype(np.float32)
        self.assertEqual(render(x,harmonic(),200,200).status,'ABSTAIN')
    def test_bad_parameter(self):
        x=harmonic()
        for bad in [True,0,301,np.nan]:
            with self.assertRaises(ValueError): render(x,x,bad,200)
    def test_bad_audio(self):
        x=harmonic()
        for bad in [x.astype(float),x[:100],x.reshape(-1,1),x*100]:
            with self.assertRaises(ValueError): render(bad,x,200,200)
    def test_immutable_geometry(self):
        x=harmonic(200,6); ref=harmonic(160,0); a=x.copy(); b=ref.copy(); r=render(x,ref,200,160)
        np.testing.assert_array_equal(x,a); np.testing.assert_array_equal(ref,b); self.assertEqual(r.audio.shape,x.shape); self.assertEqual(r.audio.dtype,np.float32)
        self.assertEqual(r.audio[0],x[0]); self.assertEqual(r.audio[-1],x[-1])
    def test_wrong_f0_refusal(self):
        x=harmonic(200,6); self.assertEqual(render(x,harmonic(),223,200).status,'ABSTAIN')
    def test_mixed_local_timbre_negative_retained(self):
        x=np.r_[harmonic(200,-6),harmonic(200,6)]; r=render(x,harmonic(),200,200)
        self.assertEqual(r.status,'RENDERED')
        self.assertGreater(score(r.audio[48000:],200,0),score(x[48000:],200,0))
    def test_extreme_shape_bound_retained(self):
        x=harmonic(200,18); r=render(x,harmonic(),200,200)
        self.assertEqual(r.status,'RENDERED'); self.assertGreater(score(r.audio,200,0),1)
        self.assertLess(score(r.audio,200,0),score(x,200,0))

if __name__=='__main__': unittest.main()
