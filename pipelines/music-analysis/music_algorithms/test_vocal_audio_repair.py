import unittest
import numpy as np
from .vocal_audio_repair import reduce_stationary_noise,repair_clipping,repair_clicks

def mse(x,y,mask=None):
    d=x.astype(float)-y.astype(float)
    return float(np.mean(d*d if mask is None else d[mask]**2))

class AudioRepairTests(unittest.TestCase):
    def test_noise(self):
        t=np.arange(96000)/48000
        x=(.2*np.sin(2*np.pi*220*t)+.08*np.sin(2*np.pi*440*t)).astype("<f4")
        rng=np.random.default_rng(4201);n=rng.normal(0,.045,len(x)).astype("<f4")
        p=rng.normal(0,.045,48000).astype("<f4");z=(x+n).astype("<f4")
        y,q=reduce_stationary_noise(z,p,explicit_dev=True)
        gain=10*np.log10(mse(z,x)/mse(y,x))
        print("CONTROL_NOISE",gain,flush=True)
        self.assertGreaterEqual(gain,3);self.assertEqual(len(y),len(x))
    def test_clip(self):
        t=np.arange(96000)/48000;x=(.6*np.sin(2*np.pi*440*t)).astype("<f4")
        threshold=float(np.float32(.54));z=np.clip(x,-threshold,threshold).astype("<f4");mask=abs(z)>=threshold
        y,q=repair_clipping(z,threshold,explicit_dev=True)
        gain=1-mse(y,x,mask)/mse(z,x,mask)
        print("CONTROL_CLIP",gain,flush=True)
        self.assertGreaterEqual(gain,.2);np.testing.assert_array_equal(y[~mask],z[~mask])
    def test_click(self):
        t=np.arange(96000)/48000;x=(.3*np.sin(2*np.pi*440*t)).astype("<f4")
        z=x.copy();runs=[[16000,16003],[48000,48003]];mask=np.zeros(len(x),dtype=bool)
        for a,b in runs:z[a:b]=-.7;mask[a:b]=True
        y,q=repair_clicks(z,runs,explicit_dev=True)
        gain=1-mse(y,x,mask)/mse(z,x,mask)
        print("CONTROL_CLICK",gain,flush=True)
        self.assertGreaterEqual(gain,.8);np.testing.assert_array_equal(y[~mask],z[~mask])
    def test_bypass_invalid(self):
        x=np.zeros(48000,dtype="<f4")
        for f in (reduce_stationary_noise,repair_clipping,repair_clicks):
            y,q=f(x);np.testing.assert_array_equal(y,x);self.assertIsNot(y,x);self.assertEqual(q["route"],"NO_CHANGE")
        with self.assertRaises(ValueError):reduce_stationary_noise(x,x,explicit_dev=True)
        with self.assertRaises(ValueError):repair_clipping(x,0,explicit_dev=True)
        with self.assertRaises(ValueError):repair_clicks(x,[[10,14],[12,16]],explicit_dev=True)
        with self.assertRaises(ValueError):repair_clicks(x,[[0,3]],explicit_dev=True)
