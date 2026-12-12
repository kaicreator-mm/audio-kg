import unittest
from unittest.mock import patch
import numpy as np
from relative_deess import Settings, render, _split, _smooth, RATE
from benchmark import fixture, change, absolute_only


class RelativeDeessTests(unittest.TestCase):
    def test_neutral(self):
        x=fixture(.1,.25); y,r=render(x,Settings(ratio=1)); self.assertEqual(r['state'],'IDENTITY'); np.testing.assert_array_equal(x,y); self.assertFalse(np.shares_memory(x,y))
        np.testing.assert_array_equal(render(x,Settings(max_cut_db=0))[0],x)
    def test_quiet_and_silence(self):
        for x in [np.zeros(4096,np.float32),fixture(.001,.001)]:
            y,r=render(x); self.assertEqual(r['state'],'IDENTITY'); np.testing.assert_array_equal(x,y)
    def test_low_relative_high_band(self):
        for lo,hi in [(.4,.035),(.3,.04),(.25,.045)]:
            x=fixture(lo,hi); y,r=render(x); self.assertEqual(r['state'],'IDENTITY'); np.testing.assert_array_equal(x,y); self.assertLess(change(x,absolute_only(x,Settings()),6500,slice(48000,86400)),-2)
    def test_target_and_protected(self):
        for lo,hi in [(.1,.15),(.12,.18),(.15,.25)]:
            x=fixture(lo,hi); orig=x.copy(); y,r=render(x); self.assertEqual(r['state'],'RENDERED'); self.assertLess(change(x,y,6500,slice(48000,86400)),-8); self.assertLess(abs(change(x,y,500,slice(48000,86400))),.001); np.testing.assert_array_equal(x,orig); self.assertEqual(y.dtype,np.float32); self.assertEqual(y.shape,x.shape)
    def test_split_reconstruction(self):
        z,b,r=_split(fixture(.2,.3)); np.testing.assert_allclose(b+r,z,atol=1e-15,rtol=0)
    def test_ballistics(self):
        s=Settings(); target=np.r_[np.full(4800,9.),np.zeros(4800)]; y=_smooth(target,s); self.assertAlmostEqual(y[143],9*(1-np.exp(-1)),places=10); self.assertAlmostEqual(y[7679],y[4799]*np.exp(-1),places=10)
    def test_gain_cap(self):
        x=fixture(.1,.3); y,r=render(x,Settings(max_cut_db=3)); self.assertLessEqual(r['max_reduction_db'],3); self.assertGreater(r['max_reduction_db'],2.99)
    def test_false_positive_retained(self):
        x=fixture(0,.2); y,r=render(x); self.assertEqual(r['state'],'RENDERED'); self.assertLess(change(x,y,6500,slice(48000,86400)),-11)
    def test_burst_and_recovery(self):
        x=fixture(.08,.25,True); y,r=render(x); i=len(x)//3; self.assertLess(change(x,y,6500,slice(i+8000,2*i-2000)),-9); self.assertGreater(np.sqrt(np.mean((y[2*i:2*i+2400]-x[2*i:2*i+2400])**2)),0)
    def test_invalid(self):
        x=fixture(.1,.2)
        for s in [Settings(ratio=True),Settings(relative_db=float('nan')),Settings(attack_ms=0),Settings(max_cut_db=19)]:
            with self.assertRaises(ValueError): render(x,s)
        for a in [x.astype(np.float64),x[:,None],x[:10],np.full(4096,np.nan,np.float32),np.full(4096,1.1,np.float32)]:
            with self.assertRaises(ValueError): render(a)
    def test_injected_range_rollback(self):
        x=fixture(.1,.25); z,b,res=_split(x); z[:]=2
        with patch('relative_deess._split',return_value=(z,b,res)):
            y,r=render(x); self.assertEqual(r['state'],'ABSTAIN_RANGE'); np.testing.assert_array_equal(x,y)

if __name__=='__main__': unittest.main()
