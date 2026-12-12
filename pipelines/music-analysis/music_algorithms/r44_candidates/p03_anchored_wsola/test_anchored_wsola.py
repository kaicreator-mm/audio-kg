import unittest
import numpy as np
from anchored_wsola import render,gap

def tone(n=96000):return (.15*np.sin(2*np.pi*220*np.arange(n)/48000)).astype(np.float32)
class WsolaTests(unittest.TestCase):
    def test_anchor(self):
        x=tone();x[48000]=.7
        for s in (.9,1.1):
            r=render(x,s,[48000]);self.assertEqual(r.status,'RENDERED');self.assertEqual(len(r.audio),round(len(x)*s));a=r.anchors[0];np.testing.assert_array_equal(r.audio[a-480:a+481],x[47520:48481])
    def test_two_anchors(self):
        x=tone(144000);r=render(x,1.1,[36000,90000]);self.assertEqual(r.status,'RENDERED');self.assertEqual(r.anchors,(39600,99000))
    def test_pitch(self):
        y=gap(tone(),105600);z=y[8000:-8000];f=np.fft.rfftfreq(len(z),1/48000)[np.argmax(abs(np.fft.rfft(z*np.hanning(len(z)))) )];self.assertLess(abs(f-220),1)
    def test_identity(self):
        x=tone();r=render(x,1.,[48000]);self.assertEqual(r.status,'IDENTITY');np.testing.assert_array_equal(r.audio,x)
    def test_gap_refusal(self):
        x=tone();r=render(x,1.1,[1000]);self.assertEqual(r.status,'ABSTAIN');np.testing.assert_array_equal(r.audio,x)
    def test_invalid(self):
        with self.assertRaises(ValueError):render(tone(),1.1,[30000,30001])
    def test_silence(self):
        r=render(np.zeros(96000,np.float32),.9,[48000]);self.assertEqual(r.status,'RENDERED');self.assertFalse(np.any(r.audio))
    def test_no_mutation(self):
        x=tone();z=x.copy();render(x,1.1,[48000]);np.testing.assert_array_equal(x,z)
    def test_seam_negative(self):
        x=tone(144000);r=render(x,1.1,[48000]);a=r.anchors[0];self.assertGreater(np.max(abs(np.diff(r.audio[a-960:a+961]))),np.max(abs(np.diff(x[48000-960:48000+961]))))
