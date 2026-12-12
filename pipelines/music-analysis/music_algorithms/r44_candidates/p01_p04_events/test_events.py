import unittest
import numpy as np
from scipy import signal
from events import *

def tone(f=200,a=.2,n=96000): return (a*np.sin(2*np.pi*f*np.arange(n)/SR)).astype(np.float32)
def noise(lo,hi,n=96000,seed=1):
    z=signal.sosfilt(signal.butter(4,[lo,hi],btype='bandpass',fs=SR,output='sos'),np.random.default_rng(seed).normal(size=n));return z/np.std(z)
def peak(x):
    x=x[12000:-12000]; return np.argmax(abs(fft.rfft(x*signal.windows.hann(len(x)))))*SR/len(x)
class Tests(unittest.TestCase):
    def test_pitch(self):
        for c in [-200,200]:
            x=tone(); y=periodic_granular_pitch(x,200,c); self.assertEqual(y.status,'RENDERED');self.assertEqual(len(y.audio),len(x));self.assertLess(abs(peak(y.audio)-200*2**(c/1200)),1)
    def test_pitch_noise_refusal(self):
        x=(.1*noise(500,8000)).astype(np.float32);y=periodic_granular_pitch(x,200,100);self.assertEqual(y.status,'ABSTAIN');np.testing.assert_array_equal(x,y.audio)
    def test_pitch_identity(self):
        x=tone();np.testing.assert_array_equal(x,periodic_granular_pitch(x,200,0).audio)
    def test_deess_tone(self):
        x=tone(6500);np.testing.assert_array_equal(x,noise_deess(x).audio)
    def test_deess_burst(self):
        x=tone(500,.025);x[24000:33600]+=(.08*noise(4700,9500)[24000:33600]).astype(np.float32);y=noise_deess(x);self.assertEqual(y.status,'RENDERED');self.assertLess(np.std(y.audio[26000:31000]),.5*np.std(x[26000:31000]));np.testing.assert_array_equal(x[:18000],y.audio[:18000])
    def test_low_burst(self):
        x=tone(600,.04);x[24000:33600]+=tone(60,.35)[24000:33600];y=transient_low_cut(x);self.assertEqual(y.status,'RENDERED');self.assertLess(np.std(y.audio[26000:31000]),.5*np.std(x[26000:31000]));np.testing.assert_array_equal(x[:18000],y.audio[:18000])
    def test_low_sustained(self):
        x=tone(60,.2);np.testing.assert_array_equal(x,transient_low_cut(x).audio)
    def test_breath(self):
        x=tone(220,.03);x[24000:33600]=(.035*noise(500,8000)[24000:33600]).astype(np.float32);y=noise_breath_control(x);self.assertEqual(y.status,'RENDERED');self.assertLess(np.std(y.audio[26000:31000]),.5*np.std(x[26000:31000]));np.testing.assert_array_equal(x[:18000],y.audio[:18000])
    def test_breath_tone(self):
        x=tone(1000,.03);np.testing.assert_array_equal(x,noise_breath_control(x).audio)
    def test_feedback(self):
        x=tone(500,.5); y=feedback_compress(x);self.assertEqual(y.status,'RENDERED');self.assertLess(np.std(y.audio[-24000:]),np.std(x[-24000:]));self.assertTrue(np.all(np.abs(y.audio)<=np.abs(x)))
    def test_feedback_neutral(self):
        x=tone();np.testing.assert_array_equal(x,feedback_compress(x,ratio=1).audio)
    def test_semantic_false_positive(self):
        # Same acoustic shape may be intentional bass, not a plosive.
        x=tone(600,.04);x[24000:33600]+=tone(60,.35)[24000:33600];r=transient_low_cut(x);self.assertLess(np.std(r.audio[26000:31000]),.5*np.std(x[26000:31000]))
    def test_feedback_not_limiter(self):
        x=tone(500,.02);x[24000:26400]=tone(500,.9)[24000:26400];r=feedback_compress(x);self.assertGreater(np.max(np.abs(r.audio[24000:24240])),.8)
    def test_outside_reported_spans(self):
        x=tone(220,.03);x[24000:33600]=(.035*noise(500,8000)[24000:33600]).astype(np.float32);r=noise_breath_control(x);mask=np.ones(len(x),bool)
        for a,b in r.spans:mask[a:b]=False
        np.testing.assert_array_equal(x[mask],r.audio[mask])
    def test_invalid(self):
        for fn in [noise_deess,transient_low_cut,noise_breath_control,feedback_compress]:
            with self.assertRaises(ValueError):fn(np.ones(48000,dtype=np.float64))
if __name__=='__main__':unittest.main()
