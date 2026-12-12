import unittest
import numpy as np
from repair import *
from scipy import signal

def tone(f=750,n=48000,a=.4): return (a*np.sin(2*np.pi*f*np.arange(n)/SR)).astype(np.float32)
class Tests(unittest.TestCase):
    def test_detection_exact(self):
        x=np.zeros(12000,np.float32); x[100:110]=.8; x[300:305]=-.8; x[500]=.8
        self.assertEqual(detect_plateaus(x),[(100,110,1),(300,305,-1)])
    def test_detection_clean(self): self.assertEqual(detect_plateaus(tone()),[])
    def test_detection_negative(self): self.assertEqual(detect_plateaus(np.full(12000,.8,np.float32)),[(0,12000,1)])
    def test_wiener_improvement(self):
        rng=np.random.default_rng(1); x=tone(); noise=rng.normal(0,.05,len(x)).astype(np.float32); ref=rng.normal(0,.05,len(x)).astype(np.float32)
        r=denoise_reference_wiener(x+noise,ref); self.assertEqual(r.status,'RENDERED'); self.assertLess(np.mean((r.audio-x)**2),np.mean(noise**2))
    def test_wiener_neutral(self):
        x=tone(); self.assertTrue(np.array_equal(denoise_reference_wiener(x,x,0).audio,x))
    def test_declip(self):
        x=tone(a=.77); y=np.clip(x,-.7,.7); r=declip_project(y,.7,2000)
        self.assertEqual(r.status,'RENDERED'); self.assertLess(np.mean((r.audio-x)**2),np.mean((y-x)**2)); self.assertTrue(np.array_equal(r.audio[np.abs(y)<.7],y[np.abs(y)<.7]))
    def test_declip_refuse(self): self.assertEqual(declip_project(np.full(12000,.8,np.float32)).status,'ABSTAIN')
    def test_ar(self):
        x=tone(); y=x.copy(); y[15000:15024]=.9; r=declick_ar(y,[(15000,15024)])
        self.assertEqual(r.status,'RENDERED'); self.assertLess(np.max(np.abs(r.audio-x)),.02); self.assertTrue(np.array_equal(r.audio[:15000],y[:15000]))
    def test_ar_noise_refuse(self):
        x=np.random.default_rng(1).normal(0,.1,12000).astype(np.float32); r=declick_ar(x,[(3000,3010)]); self.assertEqual(r.status,'ABSTAIN'); self.assertTrue(np.array_equal(x,r.audio))
    def test_ar_overlap(self):
        with self.assertRaises(ValueError): declick_ar(tone(),[(1000,1010),(1015,1020)])
    def test_spectral(self):
        x=tone(); _,_,z=signal.stft(x.astype(float),fs=SR,nperseg=1024,noverlap=768); z[14:19,60:66]=0; _,y=signal.istft(z,fs=SR,nperseg=1024,noverlap=768); y=y[:len(x)].astype(np.float32); r=spectral_inpaint(y,14,19,60,66)
        self.assertEqual(r.status,'RENDERED'); self.assertLess(np.mean((r.audio-x)**2),np.mean((y-x)**2))
    def test_spectral_empty(self): self.assertEqual(spectral_inpaint(np.zeros(12000,np.float32),14,19,10,15).status,'ABSTAIN')
    def test_spectral_local_matches_full(self):
        import baseline_preopt as old
        for n in (12001,48000,48001):
            x=tone(773,n); nf=(n+255)//256+1
            for a,b in [(2,5),(nf-5,nf-2),(10,16)]:
                r=spectral_inpaint(x,14,19,a,b); ref=old.spectral_inpaint(x,14,19,a,b)
                self.assertEqual(r.status,ref.status)
                self.assertLessEqual(np.max(np.abs(r.audio-ref.audio)),1e-7)
                lo=a*256-512; hi=min(n,(b-1)*256+512)
                self.assertTrue(np.array_equal(r.audio[:lo],x[:lo]))
                self.assertTrue(np.array_equal(r.audio[hi:],x[hi:]))
    def test_wiener_contaminated_reference_negative(self):
        x=tone(); r=denoise_reference_wiener(x,x)
        self.assertGreater(np.mean((r.audio-x)**2),.01)
    def test_declip_heavy_negative(self):
        y=np.clip(tone(a=.9),-.7,.7); r=declip_project(y,.7,2000)
        self.assertEqual(r.reason,'MASK_SUPPORT'); self.assertTrue(np.array_equal(r.audio,y))
    def test_spectral_wrong_mask_negative(self):
        x=tone(773); r=spectral_inpaint(x,14,19,60,76)
        self.assertGreater(np.mean((r.audio-x)**2),1e-4)
    def test_invalid(self):
        with self.assertRaises(ValueError): detect_plateaus(np.zeros(12000))
if __name__=='__main__': unittest.main()
