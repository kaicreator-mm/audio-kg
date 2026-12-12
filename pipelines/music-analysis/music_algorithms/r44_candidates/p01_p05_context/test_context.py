import unittest
import numpy as np
from context import *
from context import _dtw

def tone(f=440,n=96000,a=.15):return (a*np.sin(2*np.pi*f*np.arange(n)/SR)).astype(np.float32)
def rms(x):return float(np.sqrt(np.mean(x.astype(float)**2)))
def track(s=30):
    t=np.arange(0,96000,2400);f=220*2**(s*t/SR/1200);f[7]*=2;return t,f,np.ones(len(t))
def features():
    t=np.linspace(0,1,60);a=np.column_stack([.8*np.sin(7*t),.8*np.cos(11*t)]);q=np.interp(t,[0,.4,1],[0,.25,1]);b=np.column_stack([.8*np.sin(7*q),.8*np.cos(11*q)]);return a,b

def gapcase():
    x=tone(240,n=96000);x+=tone(360,n=96000,a=.07);y=x.copy();y[24000:24320]=0;return y,x

def noisy(seed=3):
    t=np.arange(96000)/SR;clean=tone(733)*((t%.5)>.2);noise=np.random.default_rng(seed).normal(0,.035,len(t));return (clean+noise).astype(np.float32),clean.astype(np.float32)
class ContextTests(unittest.TestCase):
    def test_drift(self):
        x=tone();t,f,c=track();r=pitch_drift(x,t,f,c);self.assertEqual(r.status,'OBSERVED');self.assertAlmostEqual(r.detail['slope_cents_per_second'],30,places=7);np.testing.assert_array_equal(r.audio,x)
    def test_drift_low_conf(self):
        x=tone();t,f,c=track();r=pitch_drift(x,t,f,c*0);self.assertEqual(r.status,'ABSTAIN')
    def test_drift_wrong_track(self):
        x=tone();t,f,c=track(-40);self.assertAlmostEqual(pitch_drift(x,t,f,c).detail['slope_cents_per_second'],-40,places=7)
    def test_dtw(self):
        x=tone();a,b=features();r=envelope_dtw(x,a,b);self.assertEqual(r.status,'OBSERVED');p=r.detail['path'];self.assertEqual(p[0],(0,0));self.assertEqual(p[-1],(59,59));self.assertLess(r.detail['mean_cost'],np.mean(np.sum((a-b)**2,axis=1))*.3);np.testing.assert_array_equal(x,r.audio)
    def test_dtw_unrelated(self):
        a,b=features();r=envelope_dtw(tone(),a,-b,max_mean_cost=.01);self.assertEqual(r.status,'ABSTAIN')
    def test_dtw_constant(self):
        a,b=features();self.assertEqual(envelope_dtw(tone(),a*0,b).status,'ABSTAIN')
    def test_gain(self):
        x=tone();r=gain_automation(x,[0,48000,95999],[-6,0,-3]);self.assertEqual(r.status,'RENDERED');g=10**(np.interp(np.arange(len(x)),[0,48000,95999],[-6,0,-3])/20);np.testing.assert_allclose(r.audio,x*g,atol=2e-8)
    def test_gain_refusal(self):
        x=tone(a=.9);r=gain_automation(x,[0,95999],[6,6]);self.assertEqual(r.status,'ABSTAIN');np.testing.assert_array_equal(r.audio,x)
    def test_gain_identity(self):
        x=tone();np.testing.assert_array_equal(gain_automation(x,[0,100],[0,0]).audio,x)
    def test_gap(self):
        x,c=gapcase();r=donor_gap(x,24000,24320,48000);self.assertEqual(r.status,'RENDERED');self.assertLess(rms(r.audio-c),1e-7);np.testing.assert_array_equal(r.audio[:24000],x[:24000]);np.testing.assert_array_equal(r.audio[24320:],x[24320:])
    def test_gap_wrong(self):
        x,c=gapcase();r=donor_gap(x,24000,24320,48100);self.assertEqual(r.status,'ABSTAIN');np.testing.assert_array_equal(r.audio,x)
    def test_gap_hidden(self):
        x,c=gapcase();c[24000:24320]+=tone(1100,n=320,a=.1);r=donor_gap(x,24000,24320,48000);self.assertGreater(rms(r.audio[24000:24320]-c[24000:24320]),.06)
    def test_noise(self):
        for s in [3,4,5]:
            x,c=noisy(s);r=quantile_denoise(x);self.assertEqual(r.status,'RENDERED');self.assertLess(rms(r.audio-c),rms(x-c)*.9)
    def test_noise_continuous(self):
        x=tone();r=quantile_denoise(x);self.assertLess(rms(r.audio),rms(x)*.7)
    def test_noise_identity(self):
        x=tone();np.testing.assert_array_equal(quantile_denoise(x,max_cut_db=0).audio,x)
    def test_composition(self):
        x,c=gapcase();r=donor_gap(x,24000,24320,48000);q=gain_automation(r.audio,[0,95999],[-3,-3]);self.assertEqual(q.status,'RENDERED');self.assertLess(rms(q.audio-c*10**(-3/20)),1e-7)
    def test_dtw_equivalence(self):
        from baseline_preopt import dtw_baseline
        rng=np.random.default_rng(26)
        for n,m in [(8,8),(15,19),(64,52),(100,100)]:
            a=rng.normal(size=(n,3));b=rng.normal(size=(m,3));self.assertEqual(_dtw(a,b,12,.01),dtw_baseline(a,b,12,.01))
        a=np.zeros((8,1));self.assertEqual(_dtw(a,a,2,0),dtw_baseline(a,a,2,0))
    def test_bad_geometry(self):
        x=tone();self.assertRaises(ValueError,donor_gap,x,24000,24320,24100);self.assertRaises(ValueError,gain_automation,x,[10,5],[0,1]);self.assertRaises(ValueError,quantile_denoise,x,quantile=.9)
if __name__=='__main__':unittest.main()
