import unittest
import numpy as np
from r43_f06_short_render import render, digest

class ShortRender(unittest.TestCase):
    def fixture(self,f,n):
        t=np.arange(n)/48000
        return (.2*np.cos(2*np.pi*f*t)+.035*np.cos(4*np.pi*f*t)).astype('<f4')
    def estimate(self,x):
        n=len(x);w=np.hanning(n);z=np.abs(np.fft.rfft(x*w,262144));k=int(np.argmax(z[400:4000]))+400
        a,b,c=np.log(z[k-1:k+2]);return (k+.5*(a-c)/(a-2*b+c))*48000/262144
    def test_signed_short_render(self):
        for f,n in ((300,6144),(220,12000),(440,24000)):
            x=np.r_[np.zeros(123,dtype='<f4'),self.fixture(f,n),np.zeros(99,dtype='<f4')];x[0]=-0.
            h=digest(x)
            for c in (-50,50):
                y,r=render(x,(123,123+n),f,c,explicit_dev=True)
                self.assertEqual(r['state'],'RENDERED',r)
                a,b=r['edit_support'];fade=r['fade_frames'];p=self.estimate(y[a+fade:b-fade]);e=1200*np.log2(p/f)-c
                print('SHIFT',f,n,c,p,e)
                self.assertLess(abs(e),12)
                self.assertEqual(y[:a+1].tobytes(),x[:a+1].tobytes());self.assertEqual(y[b-1:].tobytes(),x[b-1:].tobytes())
                self.assertEqual(len(x),len(y));self.assertEqual(digest(x),h);self.assertEqual(r['output_sha256'],digest(y))
    def test_abstentions(self):
        for x,f in ((np.zeros(6144,dtype='<f4'),300),(np.random.default_rng(4).normal(0,.04,6144).astype('<f4'),300),(self.fixture(80,6144),80)):
            y,r=render(x,(0,len(x)),f,50,explicit_dev=True)
            print('ABSTAIN',r['reason']);self.assertEqual(r['state'],'ABSTAIN');self.assertEqual(y.tobytes(),x.tobytes())
    def test_identity_invalid(self):
        x=self.fixture(300,6144);y,r=render(x,(0,len(x)),300,0);self.assertEqual(r['state'],'NO_CHANGE');self.assertEqual(y.tobytes(),x.tobytes())
        for s,f,c,auth in (((0,6144),300,50,1),((0,6143),300,50,True),((0,6144),True,50,True),((0,6144),300,25,True)):
            with self.assertRaises(ValueError):render(x,s,f,c,explicit_dev=auth)
        with self.assertRaises(ValueError):render(x.astype(float),(0,6144),300,50,explicit_dev=True)
if __name__=='__main__':unittest.main()
