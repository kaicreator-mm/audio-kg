import unittest
import numpy as np
from scipy import signal
from algorithms import cepstral_formant, phase_vocoder, SR

def tone(f=220,n=48000): return (.15*np.sin(2*np.pi*f*np.arange(n)/SR)).astype(np.float32)
def voiced(f0=120,f1=700,f2=2000,n=48000):
    t=np.arange(n)/SR; y=np.zeros(n)
    for f in np.arange(f0,6000,f0):
        amp=(.08+np.exp(-.5*((f-f1)/220)**2)+.6*np.exp(-.5*((f-f2)/350)**2))/np.sqrt(f/f0)
        y+=amp*np.cos(2*np.pi*f*t+.19*f/f0)
    return (y*.45/np.max(np.abs(y))).astype(np.float32)
def freq(x):
    x=x[len(x)//4:3*len(x)//4]; a=np.abs(np.fft.rfft(x*np.hanning(len(x)),n=262144)); return np.argmax(a)*SR/262144

def band_centroid(x,lo=400,hi=1100):
    x=x[480:-480]; f=np.fft.rfftfreq(len(x),1/SR); p=np.abs(np.fft.rfft(x*np.hanning(len(x))))**2; m=(f>=lo)&(f<=hi); return (f[m]@p[m])/p[m].sum()

class Test(unittest.TestCase):
    def test_identity(self):
        x=tone(); self.assertEqual(cepstral_formant(x,1,220).audio.tobytes(),x.tobytes()); self.assertEqual(phase_vocoder(x,1).audio.tobytes(),x.tobytes())
    def test_silence(self):
        x=np.zeros(48000,np.float32); self.assertEqual(cepstral_formant(x,1.1,120).status,'ABSTAIN'); self.assertEqual(len(phase_vocoder(x,1.2).audio),57600)
    def test_noise_abstain(self):
        x=np.random.default_rng(2).normal(0,.03,48000).astype(np.float32); r=cepstral_formant(x,1.1,120); self.assertEqual(r.status,'ABSTAIN'); self.assertEqual(r.audio.tobytes(),x.tobytes())
    def test_formant_direction(self):
        x=voiced(); a=cepstral_formant(x,1.15,120); b=cepstral_formant(x,.85,120); self.assertEqual(a.status,'RENDERED'); self.assertEqual(b.status,'RENDERED'); self.assertGreater(band_centroid(a.audio),band_centroid(x)); self.assertLess(band_centroid(b.audio),band_centroid(x))
    def test_formant_geometry(self):
        x=voiced(); before=x.tobytes(); r=cepstral_formant(x,1.1,120); self.assertEqual(len(r.audio),len(x)); self.assertEqual(r.audio[0],x[0]); self.assertEqual(r.audio[-1],x[-1]); self.assertEqual(x.tobytes(),before); self.assertEqual(r.audio.dtype,np.float32)
    def test_stretch_pitch_length(self):
        for f in [220,440,993]:
            for ratio in [.8,1.25]:
                x=tone(f); r=phase_vocoder(x,ratio); self.assertEqual(r.status,'RENDERED'); self.assertEqual(len(r.audio),round(len(x)*ratio)); self.assertLess(abs(freq(r.audio)-f),.5)
    def test_steady_level(self):
        x=tone(440); r=phase_vocoder(x,1.2); y=r.audio[6000:-6000]; self.assertLess(abs(20*np.log10(np.sqrt(np.mean(y*y))/.15*np.sqrt(2))),.5)
    def test_impulse_limitation(self):
        x=np.zeros(48000,np.float32); x[24000]=.8
        for ratio in [.8,1.25]:
            r=phase_vocoder(x,ratio); self.assertEqual(r.status,"RENDERED"); self.assertGreater(abs(np.argmax(np.abs(r.audio))-round(24000*ratio)),48)
    def test_invalid(self):
        for x in [np.zeros(100,np.float32),np.zeros(48000),np.full(48000,np.nan,np.float32),np.full(48000,1.1,np.float32)]:
            with self.assertRaises(ValueError): phase_vocoder(x,1.1)
        with self.assertRaises(ValueError): phase_vocoder(tone(),True)
        with self.assertRaises(ValueError): cepstral_formant(tone(),1.1,0)
    def test_stretch_immutable(self):
        x=tone(); before=x.tobytes(); r=phase_vocoder(x,1.25); self.assertEqual(x.tobytes(),before); self.assertEqual(r.audio.dtype,np.float32); self.assertTrue(np.isfinite(r.audio).all())

if __name__=='__main__': unittest.main()
