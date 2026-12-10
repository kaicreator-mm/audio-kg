import unittest
import numpy as np
from scipy.ndimage import uniform_filter1d
from .vocal_local_timing import edit_local_timing

class TimingTests(unittest.TestCase):
    def test_known_event_both_directions(self):
        t=np.arange(96000)/48000
        x=((.06+.3*np.exp(-.5*((t-1)/.035)**2))*np.cos(2*np.pi*200*t)).astype("<f4")
        a,b=24000,72000
        for shift in (-1920,1920):
            y,q=edit_local_timing(x,48000,48000+shift,a,b,explicit_dev=True)
            peak=int(np.argmax(uniform_filter1d(y.astype(float)**2,960)))
            z=y[a+4800:b-4800];f=np.fft.rfftfreq(len(z),1/48000)
            hz=f[np.argmax(abs(np.fft.rfft(z*np.hanning(len(z)))))]
            err=abs(1200*np.log2(hz/200))
            print("TIMING_CONTROL",shift,peak,abs(peak-(48000+shift)),err,flush=True)
            self.assertLessEqual(abs(peak-(48000+shift)),720)
            self.assertLessEqual(err,10)
            self.assertEqual(len(y),len(x));np.testing.assert_array_equal(y[:a],x[:a]);np.testing.assert_array_equal(y[b:],x[b:])
            self.assertEqual(y[a],x[a]);self.assertEqual(y[b-1],x[b-1])
    def test_bypass(self):
        x=np.zeros(48000,dtype="<f4");y,q=edit_local_timing(x)
        np.testing.assert_array_equal(y,x);self.assertIsNot(y,x);self.assertEqual(q["route"],"NO_CHANGE")
    def test_invalid(self):
        x=np.zeros(96000,dtype="<f4")
        for a,b,s,d in ((24000,72000,48000,48001),(24000,72000,24000,25920),(24000,72000,48000.,49920),(24000,72000,48000,72000)):
            with self.assertRaises(ValueError):edit_local_timing(x,s,d,a,b,explicit_dev=True)
