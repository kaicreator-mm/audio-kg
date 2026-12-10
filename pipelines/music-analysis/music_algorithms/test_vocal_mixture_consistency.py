import unittest,numpy as np
from music_algorithms.vocal_mixture_consistency import project,diagnostics,compare,ROUTES
class MixTests(unittest.TestCase):
    def setUp(self):
        t=np.arange(5001)/44100;self.v=np.stack([np.sin(2*np.pi*400*t),np.sin(2*np.pi*400*t+.1)],axis=1)*.2;self.o=np.stack([np.sin(2*np.pi*2000*t)]*2,axis=1)*.2;self.m=self.v+self.o;self.err=.05*self.v
    def test_consistency(self):
        for route in ROUTES[1:]:
            a,b=project(self.m,self.v+self.err,self.o,route);np.testing.assert_allclose(a+b,self.m,atol=1e-12)
    def test_preserve(self):
        a,b=project(self.m,self.v+self.err,self.o,"preserve_vocal");np.testing.assert_array_equal(a,self.v+self.err)
    def test_equal(self):
        a,b=project(self.m,self.v+self.err,self.o,"equal");np.testing.assert_allclose(a,self.v+self.err*.5,atol=1e-12)
    def test_silence(self):
        a=np.zeros_like(self.m);self.assertIsNone(diagnostics(a,a,a)["relative_rms"]);self.assertTrue(np.isfinite(project(a,a,a,"tf_power")[0]).all())
    def test_cancellation(self):
        d=compare(self.m,self.v+self.err,self.o-self.err);self.assertLess(d["baseline"]["relative_rms"],1e-12)
    def test_nonfinite(self):
        x=self.m.copy();x[0,0]=np.nan
        with self.assertRaises(ValueError):project(x,self.v,self.o,"equal")
    def test_shape(self):
        with self.assertRaises(ValueError):project(self.m[:,0],self.v,self.o,"equal")
