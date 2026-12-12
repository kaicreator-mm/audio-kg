import unittest
import numpy as np
import block_chain as c
import workflows as w
from dataclasses import replace

class BlockChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x,cls.h,cls.s=c.fixture(0)
        cls.ref,cls.ok=c.whole(cls.x,cls.h,cls.s)
        cls.y,cls.r=c.run(cls.x,cls.h,cls.s,12000)
    def test_catalog_bindings(self):self.assertEqual(set(c.pins()),set(c.IDS))
    def test_historical_parity(self):
        self.assertTrue(self.ok);self.assertLess(c.rmse(self.y,self.ref),2e-8)
        self.assertEqual(self.r['status'],'RENDERED');self.assertEqual(self.y.dtype,np.float32)
    def test_partition_invariance(self):
        for b in (1024,12307,48000):
            y,r=c.run(self.x,self.h,self.s,b);self.assertLess(c.rmse(y,self.y),2e-8);self.assertEqual(r['completed_blocks'],(len(y)+b-1)//b)
    def test_reset_negative(self):
        y,r=c.run(self.x,self.h,self.s,12000,reset=True);self.assertFalse(r['selected']);self.assertGreater(c.rmse(y,self.ref),.005)
    def test_cache_parity(self):
        y,r=c.run(self.x,self.h,self.s,12000,cache=False);np.testing.assert_array_equal(y,self.y);self.assertEqual(r['ir_transforms'],8);self.assertEqual(self.r['ir_transforms'],1)
    def test_state_not_shared_between_runs(self):
        c.run(self.x,self.h,self.s,1024);y,r=c.run(self.x,self.h,self.s,12000);np.testing.assert_array_equal(y,self.y);self.assertEqual(r,self.r)
    def test_late_rollback(self):
        x,h,s=c.fixture(3);y,r=c.run(x,h,s,12000);self.assertEqual(r['status'],'ABSTAIN');self.assertGreater(r['completed_blocks'],0);self.assertFalse(r['selected']);np.testing.assert_array_equal(y,x);self.assertIsNot(y,x)
    def test_short_tail(self):
        x=self.x[:12001];y,r=c.run(x,self.h,self.s,12000);ref,ok=c.whole(x,self.h,self.s);self.assertTrue(ok);self.assertEqual(len(y),12001);self.assertEqual(r['completed_blocks'],2);self.assertLess(c.rmse(y,ref),2e-8)
    def test_long_ir_crosses_blocks(self):
        h=np.zeros(48000);h[0]=.8;h[33000]=.2;h[-1]=-.1
        y,r=c.run(self.x,h,self.s,4096);ref,ok=c.whole(self.x,h,self.s);self.assertTrue(ok);self.assertLess(c.rmse(y,ref),2e-8)
    def test_zero(self):
        x=np.zeros(12000,'f4');y,r=c.run(x,self.h,self.s,1024);np.testing.assert_array_equal(x,y)
    def test_immutable_input(self):
        x=self.x.copy();h=self.h.copy();a=w.fp(x);b=w.fp(h);c.run(x,h,self.s);self.assertEqual(a,w.fp(x));self.assertEqual(b,w.fp(h))
    def test_invalid(self):
        for x,h,s,b in [(self.x.astype(float),self.h,self.s,1024),(self.x,self.h,replace(self.s,ratio=True),1024),(self.x,np.array([5.,0.]),self.s,1024),(self.x,self.h,self.s,True),(self.x,self.h,self.s,48001),(np.full(12000,np.nan,'f4'),self.h,self.s,1024),(self.x,self.h,replace(self.s,order=7),1024)]:
            with self.assertRaises(ValueError):c.run(x,h,s,b)
    def test_long_fixture(self):
        x,h,s=c.fixture(2);y,r=c.run(x,h,s,8192);self.assertGreater(len(x),480000);self.assertEqual(len(y),len(x));self.assertLess(c.rmse(y,c.reference(x,h,s)),2e-8)

if __name__=='__main__':unittest.main()
