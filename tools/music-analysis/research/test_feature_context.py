"""Run in the pinned CPU runtime, not the relay's system Python."""
import unittest
import numpy as np
from feature_context import Context
class Test(unittest.TestCase):
    def fixture(self,budget=1024):
        c=Context.__new__(Context);c._cache={};c._bytes=0;c.budget=budget;return c
    def test_exact_layout_and_read_only(self):
        c=self.fixture()
        for order in ('C','F'):
            a=np.array([[.1,.2,.3],[.4,.5,.6]],dtype=np.float32,order=order)
            b=c._retain(order,a)
            self.assertEqual(a.strides,b.strides)
            self.assertEqual(a.tobytes(order=order),b.tobytes(order=order))
            self.assertFalse(b.flags.writeable)
            with self.assertRaises(ValueError):b.setflags(write=True)
            a[0,0]=10;self.assertNotEqual(a[0,0],b[0,0])
    def test_bounds(self):
        c=self.fixture(16)
        c._retain('ok',np.zeros(4,dtype=np.float32))
        for a in (np.zeros(1,dtype=np.float32),np.array([np.nan]),np.arange(8)[::2]):
            with self.assertRaises(ValueError):c._retain('bad',a)
        self.assertEqual(c._bytes,16)
        self.assertEqual(set(c._cache),{'ok'})
    def test_noncontiguous_rejected(self):
        c=self.fixture()
        with self.assertRaises(ValueError):c._retain('bad',np.arange(16).reshape(4,4)[::2,::2])
        self.assertEqual(c._bytes,0)
if __name__=='__main__':unittest.main()
