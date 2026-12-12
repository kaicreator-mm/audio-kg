import unittest
import numpy as np
from practical import *
from practical import _block_rms,_block_rms_scalar

def tone(f=200,n=96000,a=.2):return (a*np.sin(2*np.pi*f*np.arange(n)/SR)).astype(np.float32)
def rmse(a,b):return float(np.sqrt(np.mean((a.astype(float)-b.astype(float))**2)))
class Tests(unittest.TestCase):
    def test_am(self):
        t=np.arange(96000)/SR;x=(tone()*(1+.3*np.sin(2*np.pi*5*t))).astype(np.float32);r=amplitude_modulation_observe(x);self.assertEqual(r.status,'OBSERVED');self.assertAlmostEqual(r.detail['depth'],.3,places=5);np.testing.assert_array_equal(r.audio,x)
    def test_am_negative(self):self.assertEqual(amplitude_modulation_observe(tone()).status,'ABSTAIN')
    def test_harmonics(self):
        h=tone();n=tone(712,a=.1);r=harmonic_residual_balance(h+n);self.assertEqual(r.status,'RENDERED');self.assertLess(rmse(r.audio,h+n*10**(-6/20)),1e-7)
    def test_harmonic_leakage(self):
        h=tone();n=tone(713,a=.1);r=harmonic_residual_balance(h+n);self.assertEqual(r.status,"RENDERED");self.assertGreater(rmse(r.audio,h+n*10**(-6/20)),1e-4)
    def test_harmonics_unstable(self):
        x=tone();x[48000:]*=-1;self.assertEqual(harmonic_residual_balance(x).status,'ABSTAIN')
    def test_onset(self):
        x=tone();x[:24000]=0;x[48000:]=0;r=energy_onsets(x);self.assertEqual(r.detail['frames'],[24000]);np.testing.assert_array_equal(r.audio,x)
    def test_onset_intent(self):
        x=tone();x[:24000]*=.05;r=energy_onsets(x);self.assertIn(24000,r.detail['frames'])
    def test_tempo(self):
        x=tone(n=480000);v=np.zeros(1000);v[::50]=1;r=tempo_periodicity(x,v);self.assertEqual(r.status,'OBSERVED');self.assertEqual(r.detail['bpm'],120);np.testing.assert_array_equal(r.audio,x)
    def test_tempo_flat(self):self.assertEqual(tempo_periodicity(tone(n=480000),np.zeros(1000)).status,'ABSTAIN')
    def test_duck(self):
        x=tone();ref=tone(500,a=.4);ref[:24000]=0;ref[48000:]=0;r=external_sidechain_duck(x,ref);self.assertEqual(r.status,'RENDERED');np.testing.assert_allclose(r.audio[25000:47000],x[25000:47000]*10**(-9/20),atol=1e-7);np.testing.assert_array_equal(r.audio[50000:],x[50000:])
    def test_duck_reference(self):
        with self.assertRaises(ValueError):external_sidechain_duck(tone(),tone(n=48000))
    def test_crossfeed(self):
        x=np.column_stack((tone(),np.zeros(96000,np.float32)));r=stereo_crossfeed(x,.25,12);np.testing.assert_allclose(r.audio[:,0],.75*x[:,0],atol=3e-8);np.testing.assert_array_equal(r.audio[:12,1],0);np.testing.assert_allclose(r.audio[12:,1],.25*x[:-12,0],atol=3e-8)
    def test_crossfeed_mono_notch(self):
        x=np.column_stack((tone(2000),tone(2000)));r=stereo_crossfeed(x,.5,12);self.assertLess(np.std(r.audio[12:]),1e-7)
    def test_rider(self):
        x=tone(a=.05);r=rms_gain_rider(x,target_db=-24,max_gain_db=12);self.assertEqual(r.status,'RENDERED');self.assertAlmostEqual(20*np.log10(np.std(r.audio)),-24,places=4)
    def test_rider_floor(self):
        x=tone(a=.0001);np.testing.assert_array_equal(rms_gain_rider(x).audio,x)
    def test_wavelet(self):
        rng=np.random.default_rng(28);x=tone(100);n=rng.normal(0,.04,len(x)).astype(np.float32);r=cycle_spun_haar(x+n,n);self.assertEqual(r.status,'RENDERED');self.assertLess(rmse(r.audio,x),rmse(x+n,x))
    def test_wavelet_zero(self):
        x=tone();np.testing.assert_array_equal(cycle_spun_haar(x,np.zeros_like(x)).audio,x)
    def test_ring(self):
        x=tone(200);x[24000:28800]=0;v=x.copy();t=np.arange(4800)/SR;v[24000:28800]=.2*np.exp(-t/.03)*np.sin(2*np.pi*1000*t);r=damped_ring_remove(v,24000,28800);self.assertEqual(r.status,'RENDERED');self.assertLess(rmse(r.audio,x),1e-7);np.testing.assert_array_equal(r.audio[:24000],v[:24000]);np.testing.assert_array_equal(r.audio[28800:],v[28800:])
    def test_ring_wrong_mask(self):
        x=np.zeros(96000,np.float32);t=np.arange(4800)/SR;x[24000:28800]=.2*np.exp(-t/.03)*np.sin(2*np.pi*1000*t);self.assertLess(np.std(damped_ring_remove(x,24000,28800).audio),1e-7)
    def test_median(self):
        x=tone();v=x.copy();v[24000:24240]+=tone(6000,240,.4);r=temporal_median_spectral(v);self.assertEqual(r.status,'RENDERED');self.assertLess(rmse(r.audio,x),rmse(v,x))
    def test_median_identity(self):
        x=tone();np.testing.assert_allclose(temporal_median_spectral(x,cut_db=0).audio,x,atol=1e-7)
    def test_kernel(self):
        v=np.random.default_rng(28).normal(size=480013);np.testing.assert_array_equal(_block_rms(v,480),_block_rms_scalar(v,480))
    def test_composition(self):
        x=tone();ref=tone(600,a=.4);ref[:24000]=0;v=x.copy();t=np.arange(4800)/SR;v[24000:28800]=.2*np.exp(-t/.03)*np.sin(2*np.pi*1000*t);clean=x.copy();clean[24000:28800]=0;r=damped_ring_remove(v,24000,28800);q=external_sidechain_duck(r.audio,ref);truth=external_sidechain_duck(clean,ref);self.assertEqual(q.status,'RENDERED');self.assertLess(rmse(q.audio,truth.audio),1e-7);self.assertEqual(len(q.audio),len(x))
if __name__=='__main__':unittest.main()
