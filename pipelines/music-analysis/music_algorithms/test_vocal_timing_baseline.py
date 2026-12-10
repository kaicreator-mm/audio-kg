import unittest
import numpy as np
from scipy.ndimage import uniform_filter1d
from .vocal_timing_baseline import atempo_local,binary
from .vocal_local_timing import edit_local_timing
class TimingBaselineTests(unittest.TestCase):
    def test_controls(self):
        t=np.arange(96000)/48000
        x=((.06+.3*np.exp(-.5*((t-1)/.035)**2))*np.cos(2*np.pi*200*t)).astype("<f4")
        binary()
        for name,fn in (("wsola",edit_local_timing),("atempo",atempo_local)):
            y,q=fn(x,48000,49920,24000,72000,explicit_dev=True)
            self.assertEqual(len(y),len(x));np.testing.assert_array_equal(y[:24000],x[:24000]);np.testing.assert_array_equal(y[72000:],x[72000:])
            self.assertEqual(y[24000],x[24000]);self.assertEqual(y[71999],x[71999])
            peak=int(np.argmax(uniform_filter1d(y.astype(float)**2,960)))
            v=y[28800:67200];f=np.fft.rfftfreq(len(v),1/48000);hz=f[np.argmax(abs(np.fft.rfft(v*np.hanning(len(v)))))]
            print("CONTROL_BASELINE",name,abs(peak-49920),abs(1200*np.log2(hz/200)),flush=True)
    def test_invalid_bypass(self):
        x=np.zeros(96000,dtype="<f4");y,q=atempo_local(x,None,None,None,None)
        np.testing.assert_array_equal(x,y);self.assertEqual(q["route"],"NO_CHANGE")
        with self.assertRaises(ValueError):atempo_local(x,48000,48001,24000,72000,explicit_dev=True)
