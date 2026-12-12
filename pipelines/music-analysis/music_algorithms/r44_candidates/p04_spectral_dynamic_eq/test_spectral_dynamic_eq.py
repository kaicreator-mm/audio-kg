import unittest
import numpy as np
from spectral_dynamic_eq import Settings, render, _render, band_mask, RATE, FREQ


def tone(hz,amp,n=RATE):
    return (amp*np.sin(2*np.pi*hz*np.arange(n)/RATE)).astype(np.float32)


def gain(x,y,hz,start=12000,end=42000):
    t=np.arange(start,end); basis=np.exp(-2j*np.pi*hz*t/RATE)
    return 20*np.log10(abs(np.dot(y[start:end],basis))/abs(np.dot(x[start:end],basis)))

class TestDynamicEQ(unittest.TestCase):
    def test_neutral(self):
        x=tone(3000,.8); y,q=render(x,Settings(ratio=1)); self.assertEqual(x.tobytes(),y.tobytes()); self.assertEqual(q['status'],'IDENTITY')
    def test_below_threshold(self):
        x=tone(3000,.01); y,q=render(x); self.assertEqual(x.tobytes(),y.tobytes())
    def test_selective(self):
        x=tone(3000,.5)+tone(500,.15); y,q=render(x)
        self.assertEqual(q['status'],'RENDERED'); self.assertLess(gain(x,y,3000),-8); self.assertLess(abs(gain(x,y,500)),.05)
    def test_gain_law(self):
        x=tone(3000,.2); y,q=render(x,Settings(threshold_db=-30,ratio=2,max_cut_db=18)); expected=-(20*np.log10(.2/np.sqrt(2))+30)/2
        self.assertAlmostEqual(gain(x,y,3000),expected,delta=.12)
    def test_cut_limit(self):
        x=tone(3000,.7); y,q=render(x,Settings(max_cut_db=3)); self.assertLessEqual(q['max_cut_db'],3); self.assertAlmostEqual(gain(x,y,3000),-3,delta=.05)
    def test_mask(self):
        m=band_mask(Settings()); self.assertEqual(m[np.argmin(abs(FREQ-3000))],1); self.assertEqual(m[np.argmin(abs(FREQ-500))],0); self.assertTrue(np.all((m>=0)&(m<=1)))
    def test_geometry_and_immutability(self):
        x=tone(3000,.3,48013); saved=x.tobytes(); y,q=render(x); self.assertEqual(x.tobytes(),saved); self.assertEqual(y.shape,x.shape); self.assertEqual(y.dtype,x.dtype); self.assertFalse(q['execution_authority']); self.assertEqual(q['quality'],'NOT_ASSESSED')
    def test_reject_invalid(self):
        x=tone(3000,.3)
        for v in [Settings(ratio=True),Settings(center_hz=0),Settings(attack_ms=float('nan')),Settings(width_oct=3)]:
            with self.subTest(v=v),self.assertRaises(ValueError): render(x,v)
        for z in [x.astype('float64'),x[:100],np.full_like(x,np.nan),x*10,x[:,None]]:
            with self.subTest(shape=z.shape),self.assertRaises(ValueError):render(z)
    def test_burst_and_recovery(self):
        x=tone(3000,.02)+np.concatenate([np.zeros(12000),tone(3000,.5,12000),np.zeros(24000)]).astype('float32'); y,q=render(x)
        self.assertLess(gain(x,y,3000,18000,23000),-8)
        self.assertLess(gain(x,y,3000,26000,30000),-2)
        self.assertGreater(gain(x,y,3000,43000,47000),-1)
    def test_block_recurrence(self):
        x=tone(3000,.3,48013)+tone(500,.12,48013)
        y,q=render(x); z,r=_render(x,Settings(),RATE,1)
        np.testing.assert_allclose(y,z,atol=1e-7,rtol=0); self.assertAlmostEqual(q["max_cut_db"],r["max_cut_db"],places=10)
    def test_minimum_length(self):
        x=tone(3000,.3,2048); y,q=render(x); self.assertEqual(len(y),len(x)); self.assertTrue(np.isfinite(y).all())

if __name__=='__main__':unittest.main()
