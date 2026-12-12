import unittest
import numpy as np
from alternatives import *
N=48000; T=np.arange(N)/SR

def tone(f=440,amp=.3,phase=0): return (amp*np.sin(2*np.pi*f*T+phase)).astype(np.float32)
def mse(a,b): return np.mean((a.astype(float)-b)**2)

class Tests(unittest.TestCase):
    def test_click_exact(self):
        for f in (300,600,900):
            x=tone(f); y=x.copy(); y[12001]+=.5; y[24001]-=.5
            np.testing.assert_array_equal(click_innovations(y),[12001,24001]); self.assertEqual(len(click_innovations(x)),0)
    def test_click_intentional_impulse_negative(self):
        x=tone(); x[20000]=.8; self.assertIn(20000,click_innovations(x))
    def test_click_invalid(self):
        with self.assertRaises(ValueError): click_innovations(tone(),factor=True)
    def test_gate_pairs(self):
        for seed in (1,2,3):
            x=tone(440,.25); x[:12000]=0; y=(x+np.random.default_rng(seed).normal(0,.04,N)).astype('f'); r=noise_profile_gate(y,0,12000)
            self.assertEqual(r.status,'RENDERED'); self.assertLess(mse(r.audio,x),mse(y,x)/5)
    def test_gate_identity_invalid(self):
        x=tone(); r=noise_profile_gate(x,0,12000,floor_db=0); np.testing.assert_array_equal(x,r.audio)
        with self.assertRaises(ValueError): noise_profile_gate(x,0,100)
    def test_gate_contamination(self):
        x=tone(); r=noise_profile_gate(x,0,12000); self.assertGreater(mse(r.audio,x),.005)
    def test_declip_pairs_and_protection(self):
        for f in (300,600,900):
            x=tone(f,.81,.13); y=np.clip(x,-.8,.8); r=local_quadratic_declip(y); self.assertEqual(r.status,'RENDERED'); self.assertLess(mse(r.audio,x),mse(y,x)/20)
            np.testing.assert_array_equal(r.audio[np.abs(y)<.8],y[np.abs(y)<.8]); self.assertTrue(np.all(np.abs(r.audio[np.abs(y)>=.8])>=np.float32(.8)))
    def test_declip_heavy_refusal(self):
        y=np.clip(tone(300,.95),-.8,.8); r=local_quadratic_declip(y); self.assertEqual(r.status,'ABSTAIN'); np.testing.assert_array_equal(y,r.audio)
    def test_declip_identity_and_mismatch(self):
        x=tone(); np.testing.assert_array_equal(local_quadratic_declip(x).audio,x)
        r=local_quadratic_declip(tone(440,.9)); self.assertEqual(r.reason,'CEILING_MISMATCH')
    def test_hermite_pairs(self):
        for f in (220,440,880):
            x=tone(f); y=x.copy(); y[24000:24008]=.8; r=hermite_declick(y,[(24000,24008)]); self.assertEqual(r.status,'RENDERED'); self.assertLess(mse(r.audio,x),mse(y,x)/100)
            np.testing.assert_array_equal(r.audio[:24000],y[:24000]); np.testing.assert_array_equal(r.audio[24008:],y[24008:])
    def test_hermite_wrong_span(self):
        x=tone(1000); r=hermite_declick(x,[(12000,12032)]); self.assertGreater(mse(r.audio[12000:12032],x[12000:12032]),.0001)
    def test_hermite_invalid_and_identity(self):
        x=tone(); np.testing.assert_array_equal(hermite_declick(x,[]).audio,x)
        with self.assertRaises(ValueError): hermite_declick(x,[(12000,12033)])
    def test_ar_pairs_and_protection(self):
        for b in (16,24,32):
            x=tone(b*SR/1024,.25); y=x.copy(); y[256*50:256*54]=0; r=ar_spectral_inpaint(y,b-2,b+3,48,57); self.assertEqual(r.status,'RENDERED'); self.assertLess(mse(r.audio,x),mse(y,x)/10)
            np.testing.assert_array_equal(r.audio[:48*256-512],y[:48*256-512]); np.testing.assert_array_equal(r.audio[56*256+512:],y[56*256+512:])
    def test_ar_noise_refusal(self):
        x=(.08*np.random.default_rng(4).normal(size=N)).astype('f'); r=ar_spectral_inpaint(x,20,25,48,57); self.assertEqual(r.status,'ABSTAIN'); np.testing.assert_array_equal(x,r.audio)
    def test_ar_invalid_and_silence(self):
        x=np.zeros(N,np.float32); r=ar_spectral_inpaint(x,20,25,48,57); self.assertEqual(r.status,'ABSTAIN'); np.testing.assert_array_equal(x,r.audio)
        with self.assertRaises(ValueError): ar_spectral_inpaint(x,20,25,1,4)
    def test_invalid_audio_all(self):
        x=tone().astype(float)
        for fn,args in ((click_innovations,()),(noise_profile_gate,(0,12000)),(local_quadratic_declip,()),(hermite_declick,([],)),(ar_spectral_inpaint,(20,25,48,57))):
            with self.assertRaises(ValueError): fn(x,*args)
if __name__=='__main__': unittest.main()
