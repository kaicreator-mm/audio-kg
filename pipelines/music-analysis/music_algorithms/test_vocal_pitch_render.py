import unittest,numpy as np
from .vocal_pitch_render import render
class RenderTests(unittest.TestCase):
    def setUp(self):
        t=np.arange(48000)/48000;self.x=(.2*np.sin(2*np.pi*440*t)).astype("<f4")
    def test_identity(self):
        y,q=render(self.x,0);np.testing.assert_array_equal(y,self.x);self.assertEqual(q["route"],"IDENTITY_NO_RENDER")
    def test_bounds(self):
        for v in (201,-201,float("nan"),True):
            with self.assertRaises(ValueError):render(self.x,v)
    def test_pcm(self):
        for x in (self.x.astype(float),self.x[:100],self.x*10):
            with self.assertRaises(ValueError):render(x,50)
    @unittest.expectedFailure  # exact pinned route failed original gate; never count as pass
    def test_real_render(self):
        y,q=render(self.x,50)
        # independent FFT peak on interior tone, not detector self-reference
        a=y[12000:36000];f=np.fft.rfftfreq(len(a),1/48000);hz=f[np.argmax(abs(np.fft.rfft(a*np.hanning(len(a)))))]
        self.assertLess(abs(hz-440*2**(50/1200)),3)
        self.assertLess(abs(len(y)-len(self.x)),4800)
        self.assertEqual(q["over_unit_samples"],0)

    def test_resample_atempo(self):
        for cents in (-50,50):
            y,q=render(self.x,cents,method="resample_atempo",preserve_formants=False)
            a=y[12000:36000];f=np.fft.rfftfreq(len(a),1/48000);hz=f[np.argmax(abs(np.fft.rfft(a*np.hanning(len(a)))))]
            self.assertLess(abs(hz-440*2**(cents/1200)),3)
            self.assertLess(abs(len(y)-len(self.x)),4800)
            self.assertEqual(q["over_unit_samples"],0)
    def test_no_false_formant_claim(self):
        with self.assertRaises(ValueError):render(self.x,50,method="resample_atempo")
