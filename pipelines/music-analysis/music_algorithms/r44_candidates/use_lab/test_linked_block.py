import importlib.util,json,unittest
import numpy as np
import linked_block as m
import block_chain as c
JIT=importlib.util.find_spec('numba') is not None
class LinkedTests(unittest.TestCase):
    def test_envelope_branch(self):
        e,v=m.envelope(np.array([1.,0.,.2]),.5,.9,0.)
        np.testing.assert_allclose(e,[.5,.45,.425],atol=1e-15);self.assertAlmostEqual(v,.425)
    @unittest.skipUnless(JIT,'optional JIT backend absent')
    def test_jit_parity(self):
        rng=np.random.default_rng(52);p=rng.random(50013);p[100:120]=0
        a=np.exp(-1/240);b=np.exp(-1/3840)
        e,v=m.envelope(p,a,b,.31);z,u=m.compiled()(p,a,b,.31)
        np.testing.assert_array_equal(e,z);self.assertEqual(v,u)
    def test_mono_prior(self):
        x,h,s=m.fixture(0);a,r=m.run(x,h,s,8192);b,_=c.run(x,h,s,8192)
        np.testing.assert_array_equal(a,b);self.assertTrue(r['selected'])
    def test_stereo_reference(self):
        x,h,s=m.fixture(1);a,r=m.run(x,h,s,4096);b=m.reference(x,h,s)
        self.assertLess(c.rmse(a,b),2e-8);self.assertEqual(a.shape,x.shape)
    def test_partition(self):
        x,h,s=m.fixture(1);a,_=m.run(x,h,s,8192);b,_=m.run(x,h,s,2048)
        self.assertLess(c.rmse(a,b),2e-8)
    def test_single_tail(self):
        x,h,s=m.fixture(1);x=x[:16385];a,r=m.run(x,h,s,4096);self.assertEqual(r['completed_blocks'],5);self.assertLess(c.rmse(a,m.reference(x,h,s)),2e-8)
    def test_shared_gain(self):
        x,h,s=m.fixture(1);q=x[:12000];d,v,g=m.compress(q,s,0.,'scalar');np.testing.assert_array_equal(d,(q*g[:,None]).astype('f4'));self.assertLess(g.min(),1.)
    def test_right_detector(self):
        x=np.zeros((12000,2),'f4');x[:,1]=.6;x[:,0]=.02
        d,_,g=m.compress(x,c.Settings(),0.,'scalar');self.assertLess(g[-1],.5);self.assertLess(d[-1,0],.01)
    def test_zero_and_swap(self):
        x,h,s=m.fixture(1);x=x[:16385];a,_=m.run(x,h,s,4096);b,_=m.run(x[:,::-1],h,s,4096);np.testing.assert_array_equal(a,b[:,::-1]);z=np.zeros_like(x);v,_=m.run(z,h,s,4096);np.testing.assert_array_equal(z,v)
    def test_rollback(self):
        x,h,s=m.fixture(3);a,r=m.run(x,h,s,12000);self.assertEqual(r['status'],'ABSTAIN');self.assertGreater(r['completed_blocks'],0);self.assertFalse(r['selected']);np.testing.assert_array_equal(x,a)
    def test_right_invalid(self):
        x,h,s=m.fixture(1);x[0,1]=np.nan
        with self.assertRaises(ValueError):m.run(x,h,s)
        x[0,1]=1.1
        with self.assertRaises(ValueError):m.run(x,h,s)
    def test_invalid_shape_backend(self):
        x,h,s=m.fixture(1)
        for a in (x[:,:1],np.zeros((12000,3),'f4'),x.astype(float)):
            with self.assertRaises(ValueError):m.run(a,h,s)
        with self.assertRaises(ValueError):m.run(x,h,s,backend='auto')
    @unittest.skipUnless(JIT,'optional JIT backend absent')
    def test_jit_whole(self):
        x,h,s=m.fixture(1);a,r=m.run(x,h,s,4096);b,t=m.run(x,h,s,4096,backend='jit');np.testing.assert_array_equal(a,b);self.assertEqual(r['min_gain'],t['min_gain'])
    @unittest.skipUnless(JIT,'optional JIT backend absent')
    def test_evidence(self):
        self.assertEqual(m.evaluate(),json.loads((m.HERE/'LINKED-RESULTS.json').read_text()))
