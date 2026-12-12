import unittest
import numpy as np
from scipy import signal
from pitch import pitch_shift,expression_modulate,SR

def tone(f=220,n=96000,a=.3):
    return (a*np.sin(2*np.pi*f*np.arange(n)/SR)).astype(np.float32)

def peak(x):
    z=x[4800:-4800].astype(float); n=len(z); p=np.abs(np.fft.rfft(z*np.hanning(n))); k=np.argmax(p); v=np.log(p[k-1:k+2]); return (k+.5*(v[0]-v[2])/(v[0]-2*v[1]+v[2]))*SR/n

def depth(x,f,rate):
    a=signal.hilbert(x.astype(float)); inst=np.diff(np.unwrap(np.angle(a)))*SR/(2*np.pi); t=(np.arange(len(inst))+.5)/SR; sl=slice(4800,-4800); c=1200*np.log2(np.maximum(inst[sl],1e-3)/f); m=np.column_stack((np.ones(len(c)),np.sin(2*np.pi*rate*t[sl]),np.cos(2*np.pi*rate*t[sl]))); return np.linalg.lstsq(m,c,rcond=None)[0]

class Pitch(unittest.TestCase):
    def test_signed_pitch(self):
        for c in [-300,-100,100,300]:
            with self.subTest(c=c):
                x=tone(); r=pitch_shift(x,c); self.assertEqual(r.status,'RENDERED'); self.assertEqual(r.audio.shape,x.shape); self.assertLess(abs(1200*np.log2(peak(r.audio)/220)-c),3)
    def test_neutral_exact(self):
        x=tone(); x[0]=-0.; self.assertEqual(pitch_shift(x,0).audio.tobytes(),x.tobytes()); self.assertEqual(expression_modulate(x,220,0,5).audio.tobytes(),x.tobytes())
    def test_tiny_ratio_abstain(self):
        x=tone(); r=pitch_shift(x,.01); self.assertEqual(r.status,'ABSTAIN'); self.assertEqual(x.tobytes(),r.audio.tobytes())
    def test_odd_length(self):
        x=tone(n=96001); r=pitch_shift(x,200); self.assertEqual(r.status,'RENDERED'); self.assertEqual(len(x),len(r.audio))
    def test_silence(self):
        x=np.zeros(96000,np.float32); r=pitch_shift(x,-200); self.assertEqual(r.status,'RENDERED'); self.assertFalse(r.audio.any()); self.assertEqual(expression_modulate(x,220,30,5).reason,'LOW_ENERGY')
    def test_validation(self):
        for v in [True,301,float('nan')]:
            with self.assertRaises(ValueError): pitch_shift(tone(),v)
        with self.assertRaises(ValueError): pitch_shift(tone().astype(float),100)
        with self.assertRaises(ValueError): expression_modulate(tone(),220,61,5)
    def test_signed_expression(self):
        x=tone(); old=x.tobytes()
        for c in [-50,30,50]:
            r=expression_modulate(x,220,c,5); self.assertEqual(r.status,'RENDERED'); b=depth(r.audio,220,5); self.assertLess(abs(b[1]-c),1); self.assertLess(abs(b[2]),1); self.assertEqual(r.audio[0],x[0]); self.assertEqual(r.audio[-1],x[-1]); self.assertEqual(x.tobytes(),old)
    def test_harmonics_abstain(self):
        x=tone()+tone(440,a=.15); r=expression_modulate(x,220,30,5); self.assertEqual(r.reason,'NOT_MONOCOMPONENT'); self.assertEqual(r.audio.tobytes(),x.tobytes())
    def test_noise_abstain(self):
        x=np.random.default_rng(42).normal(0,.1,96000).astype(np.float32); r=expression_modulate(x,220,30,5); self.assertEqual(r.status,'ABSTAIN'); self.assertEqual(r.audio.tobytes(),x.tobytes())
    def test_short_abstain(self):
        x=tone(n=24000); r=expression_modulate(x,220,30,5); self.assertEqual(r.reason,'INSUFFICIENT_CYCLES')
    def test_input_mutation(self):
        x=tone(); old=x.tobytes(); pitch_shift(x,200); self.assertEqual(x.tobytes(),old)
if __name__=='__main__': unittest.main()
