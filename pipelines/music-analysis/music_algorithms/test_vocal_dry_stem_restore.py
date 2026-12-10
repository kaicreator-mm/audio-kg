import unittest
import numpy as np
from scipy.signal import lfilter
from .vocal_dry_stem_restore import cancel_reflections,cancel_leakage

def mse(x,y):
    d=x.astype(float)-y.astype(float);return float(np.mean(d*d))
def improvement(x,z,y):
    return 10*np.log10(mse(x,z)/max(mse(x,y),1e-30))

class DryRestoreTests(unittest.TestCase):
    def test_reflection(self):
        t=np.arange(96000)/48000;x=(.2*np.sin(2*np.pi*220*t)+.08*np.sin(2*np.pi*663*t)).astype("<f4")
        h=np.zeros(2401);h[0]=1;h[960]=.25;h[2400]=-.12
        z=lfilter(h,[1],x.astype(float)).astype("<f4")
        y,q=cancel_reflections(z,[[960,.25],[2400,-.12]],explicit_dev=True)
        gain=improvement(x,z,y);print("CONTROL_REFLECTION",gain,flush=True)
        self.assertGreaterEqual(gain,20);self.assertEqual(len(y),len(x));self.assertLessEqual(q["inverse_linf_gain_bound"],2.5)
    def test_leakage(self):
        t=np.arange(100800)/48000;r=(.2*np.sin(2*np.pi*773*t)).astype("<f4")
        x=(.2*np.sin(2*np.pi*220*t)).astype("<f4");x[:4800]=0
        z=(x+.35*r.astype(float)).astype("<f4")
        y,q=cancel_leakage(z,r,[0,4800],explicit_dev=True)
        gain=improvement(x[4800:],z[4800:],y[4800:]);err=abs(q["coefficient"]-.35)
        print("CONTROL_LEAKAGE",gain,err,flush=True)
        self.assertGreaterEqual(gain,15);self.assertLessEqual(err,.02);self.assertEqual(len(y),len(x))
    def test_bypass_invalid(self):
        x=np.zeros(48000,dtype="<f4")
        for f in (cancel_reflections,cancel_leakage):
            y,q=f(x);np.testing.assert_array_equal(y,x);self.assertIsNot(y,x);self.assertEqual(q["route"],"NO_CHANGE")
        for p in ([[960,.61]],[[960,.3],[480,.1]],[[1,.1]],[[960,float("nan")]]):
            with self.assertRaises(ValueError):cancel_reflections(x,p,explicit_dev=True)
        with self.assertRaises(ValueError):cancel_leakage(x,x,[0,4800],explicit_dev=True)
        with self.assertRaises(ValueError):cancel_leakage(x,x,[0,4799],explicit_dev=True)
