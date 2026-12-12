import unittest
import numpy as np
from spatial import *
from spatial import _ms_block_gain
from baseline_preopt import ms_block_gain_scalar

def tone(f=220,n=48000,a=.2):return (a*np.sin(2*np.pi*f*np.arange(n)/48000)).astype(np.float32)
def amp(x,f):return abs(np.dot(x.astype(float),np.exp(-2j*np.pi*f*np.arange(len(x))/48000)))*2/len(x)
class Tests(unittest.TestCase):
    def test_cepstrum(self):
        for f in (120,180,240):
            x=sum(tone(f*k,a=.2/k) for k in range(1,7));r=cepstral_f0(x);self.assertEqual(r.status,'OBSERVED');self.assertLess(abs(r.detail['f0_hz']-f),3);np.testing.assert_array_equal(x,r.audio)
    def test_cepstrum_sparse(self):self.assertEqual(cepstral_f0(tone()).status,'ABSTAIN')
    def test_harmonic_gain(self):
        x=tone()+tone(440,a=.1)+tone(660,a=.05);r=harmonic_gain(x,220,[-6,3,0]);self.assertEqual(r.status,'RENDERED');self.assertAlmostEqual(amp(r.audio,220)/amp(x,220),10**(-6/20),places=6);self.assertAlmostEqual(amp(r.audio,440)/amp(x,440),10**(3/20),places=6);self.assertAlmostEqual(amp(r.audio,660),amp(x,660),places=6)
    def test_harmonic_unstable(self):
        x=tone();x[24000:]*=-1;self.assertEqual(harmonic_gain(x,220,[-6]).status,'ABSTAIN')
    def test_allpass(self):
        for f in (100,1000,8000):
            x=tone(f);r=allpass_delay(x,.5);self.assertEqual(r.status,'RENDERED');self.assertAlmostEqual(amp(r.audio[4800:],f),amp(x[4800:],f),places=5)
    def test_allpass_phase(self):
        x=tone(100);r=allpass_delay(x,.5);z=lambda a:np.dot(a[4800:],np.exp(-2j*np.pi*100*np.arange(len(a)-4800)/48000));self.assertAlmostEqual(-np.angle(z(r.audio)/z(x))*48000/(2*np.pi*100),.5,places=4)
    def test_envelope(self):
        rng=np.random.default_rng(27);x=(tone(500)*np.repeat(rng.uniform(.1,1,100),480)).astype(np.float32);r=np.roll(x,1440);r[:1440]=0;a=envelope_lag(r,x);self.assertEqual(a.status,'OBSERVED');self.assertEqual(a.detail['lag_frames'],1440);np.testing.assert_array_equal(a.audio,r)
    def test_envelope_flat(self):self.assertEqual(envelope_lag(tone(500),tone(500)).status,'ABSTAIN')
    def test_pan(self):
        x=tone();
        for p in (-1,0,1):
            r=equal_power_pan(x,p);self.assertEqual(r.audio.shape,(len(x),2));np.testing.assert_allclose(np.sum(r.audio**2,axis=1),x*x,atol=1e-8)
    def test_polarity(self):
        x=np.column_stack((tone(),-tone()));r=invert_polarity(x);np.testing.assert_array_equal(r.audio[:,0],r.audio[:,1]);np.testing.assert_array_equal(invert_polarity(r.audio).audio,x)
    def test_shelf(self):
        x=tone(100)+tone(8000);r=complementary_shelf(x,500,-6,'low');self.assertEqual(r.status,'RENDERED');self.assertLess(amp(r.audio[4800:],100)/amp(x[4800:],100),.55);self.assertGreater(amp(r.audio[4800:],8000)/amp(x[4800:],8000),.99)
    def test_shelf_identity(self):np.testing.assert_array_equal(complementary_shelf(tone(),gain_db=0).audio,tone())
    def test_ms(self):
        m=tone(200,a=.4);s=tone(1000,a=.05);x=np.column_stack((m+s,m-s));r=mid_side_compress(x);self.assertEqual(r.status,'RENDERED');self.assertLess(np.std(r.audio.mean(axis=1)),np.std(m));np.testing.assert_allclose((r.audio[:,0]-r.audio[:,1])*.5,s,atol=5e-8)
    def test_ms_identity(self):
        x=np.column_stack((tone(),tone()));np.testing.assert_array_equal(mid_side_compress(x,ratio=1).audio,x)
    def test_covariance(self):
        m=tone();n=tone(700,a=.1);clean=np.column_stack((m,m));noise=np.column_stack((n,-n));x=clean+noise;r=stereo_covariance_denoise(x,noise);self.assertEqual(r.status,'RENDERED');self.assertLess(np.sqrt(np.mean((r.audio-clean)**2)),1e-6)
    def test_covariance_contamination(self):
        x=np.column_stack((tone(),tone()));r=stereo_covariance_denoise(x,x);self.assertLess(np.std(r.audio),1e-8)
    def test_median(self):
        x=tone(100);y=x.copy();y[24000]=.8;r=explicit_median_click(y,[(24000,24001)]);self.assertEqual(r.status,'RENDERED');self.assertLess(abs(r.audio[24000]-x[24000]),1e-6);np.testing.assert_array_equal(r.audio[:24000],y[:24000]);np.testing.assert_array_equal(r.audio[24001:],y[24001:])
    def test_median_refusal(self):
        x=tone(8000);r=explicit_median_click(x,[(24000,24001)]);self.assertEqual(r.status,'ABSTAIN');np.testing.assert_array_equal(r.audio,x)
    def test_composition(self):
        m=tone();n=tone(700,a=.1);clean=np.column_stack((m,m));noise=np.column_stack((n,-n));r=stereo_covariance_denoise(clean+noise,noise);q=mid_side_compress(r.audio,mid_threshold_db=-24);truth=mid_side_compress(clean,mid_threshold_db=-24);self.assertEqual(q.status,'RENDERED');self.assertLess(np.sqrt(np.mean((q.audio-truth.audio)**2)),1e-6);self.assertEqual(q.audio.shape,clean.shape)
    def test_ms_kernel_equivalence(self):
        rng=np.random.default_rng(827)
        for n in (12000,12001,12345,480000):
            ms=rng.uniform(-.5,.5,(n,2));a,g=ms_block_gain_scalar(ms,[-18,-24],3);b,h=_ms_block_gain(ms,[-18,-24],3);np.testing.assert_array_equal(a,b);np.testing.assert_array_equal(g,h)
    def test_covariance_zero_noise(self):
        x=np.column_stack((tone(),tone()));r=stereo_covariance_denoise(x,np.zeros_like(x));self.assertEqual(r.status,'ABSTAIN');np.testing.assert_array_equal(r.audio,x)
    def test_invalid(self):
        with self.assertRaises(ValueError):equal_power_pan(tone(),2)
        with self.assertRaises(ValueError):explicit_median_click(tone(),[(24000,24001),(24002,24003)])
if __name__=='__main__':unittest.main()
