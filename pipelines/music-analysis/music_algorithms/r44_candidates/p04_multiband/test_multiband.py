import unittest
import numpy as np
from multiband import Band,Settings,render,split,gain

def tone(hz,amp=.3,n=96000):
    return (amp*np.sin(2*np.pi*hz*np.arange(n)/48000)).astype(np.float32)
def amplitude(x,hz):
    x=x[48000:]; t=np.arange(len(x))/48000
    return 2*abs(np.dot(x,np.exp(-2j*np.pi*hz*t)))/len(x)
def db(a,b): return 20*np.log10(a/b)

class Tests(unittest.TestCase):
    def test_neutral(self):
        x=tone(150); y,r=render(x); np.testing.assert_array_equal(x,y); self.assertEqual(r['state'],'IDENTITY'); self.assertFalse(r['execution_authority'])
    def test_reconstruction(self):
        x=np.random.default_rng(44).uniform(-.8,.8,(8192,2)).astype(np.float32); self.assertLess(np.max(abs(sum(split(x))-x)),1e-14)
    def test_selective(self):
        x=tone(150,.4)+tone(1200,.12)+tone(8000,.1); y,r=render(x,Settings((Band(-24,4),Band(),Band())))
        self.assertEqual(r['state'],'RENDERED'); self.assertLess(db(amplitude(y,150),amplitude(x,150)),-8); self.assertLess(abs(db(amplitude(y,1200),amplitude(x,1200))),.05); self.assertLess(abs(db(amplitude(y,8000),amplitude(x,8000))),.05)
    def test_mid_high(self):
        for i,f in [(1,1200),(2,8000)]:
            b=[Band()]*3;b[i]=Band(-24,4);x=tone(f,.4);y,r=render(x,Settings(tuple(b)));self.assertEqual(r['state'],'RENDERED'); self.assertLess(db(amplitude(y,f),amplitude(x,f)),-8)
    def test_stereo_link(self):
        x=tone(150,.5); a=np.stack([x,x*.25],axis=1);y,r=render(a,Settings((Band(-24,4),Band(),Band())));np.testing.assert_allclose(y[:,1],y[:,0]*.25,atol=1e-7); self.assertEqual(y.shape,a.shape)
    def test_below(self):
        x=tone(150,.001);y,r=render(x,Settings((Band(-24,4),Band(),Band())));np.testing.assert_array_equal(y,x); self.assertEqual(r['state'],'IDENTITY')
    def test_input(self):
        for x in [np.zeros(4096),np.zeros(4095,np.float32),np.full(4096,np.nan,np.float32),np.full(4096,1.1,np.float32),np.zeros((4096,3),np.float32)]:
            with self.assertRaises(ValueError): render(x)
    def test_settings(self):
        x=tone(150); 
        for s in [Settings((Band(),)),Settings((Band(-24,0),Band(),Band())),Settings(attack_ms=True),Settings(detector_ms=float('nan'))]:
            with self.assertRaises(ValueError):render(x,s)
    def test_source(self):
        x=tone(150);old=x.copy();y,r=render(x,Settings((Band(-24,4),Band(),Band())));np.testing.assert_array_equal(x,old);self.assertEqual(y.dtype,np.float32)
    def test_gain_law(self):
        b=np.full(96000,.2);s=Settings((Band(-24,4),Band(),Band()));g,r=gain(b,s.bands[0],s);self.assertAlmostEqual(20*np.log10(g[-1]),-.75*(20*np.log10(.2)+24),places=5)
    def test_range_abstain(self):
        from unittest.mock import patch
        x=np.ones(4096,np.float32)
        with patch('multiband.split',return_value=(-np.ones(4096),np.ones(4096),np.ones(4096))),patch('multiband.gain',return_value=(np.zeros(4096),20.)):
            y,r=render(x,Settings((Band(-24,4),Band(),Band()))); self.assertEqual(r['state'],'ABSTAIN_RANGE');np.testing.assert_array_equal(y,x)
if __name__=='__main__':unittest.main()
