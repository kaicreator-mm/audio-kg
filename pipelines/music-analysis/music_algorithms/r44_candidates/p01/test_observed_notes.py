import unittest
import numpy as np
from observed_notes import observe, render

def tone(hz,n=48000):
    t=np.arange(n)/48000
    return (.15*np.sin(2*np.pi*hz*t)+.04*np.sin(4*np.pi*hz*t)).astype(np.float32)

class ObservedTests(unittest.TestCase):
    def test_observe(self):
        for hz in (110,220,330,440):self.assertLess(abs(1200*np.log2(observe(tone(hz))/hz)),1.)
    def test_correction(self):
        x=tone(220*2**(35/1200)); r,h,k=render(x,[57]);self.assertEqual((r.status,k),('RENDERED',57));self.assertEqual(len(r.audio),len(x));self.assertLess(abs(1200*np.log2(observe(r.audio[4800:-4800])/220)),2)
    def test_identity(self):
        x=tone(220);r,_,_=render(x,[57]);self.assertEqual(r.status,'IDENTITY');np.testing.assert_array_equal(x,r.audio)
    def test_noise(self):
        x=np.random.default_rng(12).normal(0,.05,48000).astype(np.float32);r,_,_=render(x,[57]);self.assertEqual(r.status,'ABSTAIN');np.testing.assert_array_equal(x,r.audio)
    def test_switch(self):self.assertIsNone(observe(np.r_[tone(220,24000),tone(330,24000)]))
    def test_key_distance(self):self.assertEqual(render(tone(220),[60])[0].reason,'KEY_DISTANCE')
    def test_invalid(self):
        with self.assertRaises(ValueError):render(tone(220),[57,57])
    def test_missing_fundamental(self):
        # Even-only partials imply 440, not nominal 220; a source ambiguity.
        self.assertLess(abs(observe(tone(440))-440),.2)
    def test_independent_fft(self):
        x=tone(220*2**(-35/1200));r,_,_=render(x,[57]);z=r.audio[4800:-4800];n=262144;f=np.argmax(abs(np.fft.rfft(z*np.hanning(len(z)),n)))*48000/n;self.assertLess(abs(1200*np.log2(f/220)),2.)
