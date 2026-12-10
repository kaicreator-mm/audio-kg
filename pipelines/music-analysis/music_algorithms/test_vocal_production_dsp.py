import unittest
import numpy as np
from .vocal_production_dsp import highpass,compressor,deesser,limiter,render_vocal,CEILING

def rms(x):return np.sqrt(np.mean(np.asarray(x,dtype=float)**2))
def db_ratio(a,b):return 20*np.log10(a/b)
def band_amp(x,f):
    t=np.arange(len(x))/48000
    return abs(np.sum(x*np.exp(-2j*np.pi*f*t)))*2/len(x)

class VocalProductionTests(unittest.TestCase):
    def test_highpass(self):
        t=np.arange(96000)/48000
        x=(.2*np.sin(2*np.pi*40*t)+.2*np.sin(2*np.pi*1000*t)).astype("<f4")
        y,_=highpass(x)
        low=-db_ratio(band_amp(y[24000:],40),band_amp(x[24000:],40))
        high=abs(db_ratio(band_amp(y[24000:],1000),band_amp(x[24000:],1000)))
        print("CONTROL_EQ",low,high,flush=True)
        self.assertGreaterEqual(low,10);self.assertLessEqual(high,1)
    def test_compressor(self):
        t=np.arange(144000)/48000
        x=(np.where(t<1.5,.05,.6)*np.sin(2*np.pi*1000*t)).astype("<f4")
        y,_=compressor(x)
        q=slice(24000,60000);l=slice(108000,144000)
        reduction=db_ratio(rms(x[l]),rms(x[q]))-db_ratio(rms(y[l]),rms(y[q]))
        loss=abs(db_ratio(rms(y[q]),rms(x[q])))
        print("CONTROL_COMP",reduction,loss,flush=True)
        self.assertGreaterEqual(reduction,4);self.assertLessEqual(loss,1)
    def test_deesser(self):
        t=np.arange(96000)/48000
        x=(.10*np.sin(2*np.pi*500*t)+.4*np.sin(2*np.pi*7000*t)).astype("<f4")
        y,_=deesser(x)
        hi=-db_ratio(band_amp(y[24000:72000],7000),band_amp(x[24000:72000],7000))
        lo=abs(db_ratio(band_amp(y[24000:72000],500),band_amp(x[24000:72000],500)))
        print("CONTROL_DEESS",hi,lo,flush=True)
        self.assertGreaterEqual(hi,3);self.assertLessEqual(lo,1)
    def test_limiter(self):
        t=np.arange(48000)/48000
        x=(.9*np.sin(2*np.pi*1000*t)).astype("<f4")
        y,_=limiter(x)
        print("CONTROL_LIMIT",float(np.max(abs(y))),CEILING,flush=True)
        self.assertLessEqual(float(np.max(abs(y))),CEILING)
        z=(.2*x).astype("<f4"); yy,_=limiter(z);np.testing.assert_array_equal(yy,z)
    def test_default_invalid_chain(self):
        x=np.zeros(48000,dtype="<f4");y,q=render_vocal(x)
        np.testing.assert_array_equal(y,x);self.assertIsNot(y,x);self.assertEqual(q["route"],"NO_CHANGE")
        for bad in (["bad"],["limiter","limiter"],[], "limiter"):
            with self.assertRaises(ValueError):render_vocal(x,bad,explicit_dev=True)
        with self.assertRaises(ValueError):render_vocal(x.astype(float),["limiter"],explicit_dev=True)
        y,q=render_vocal(x,["highpass","compressor","deesser","limiter"],explicit_dev=True)
        self.assertEqual(len(y),len(x));self.assertEqual(len(q["stages"]),4)
