import unittest
import numpy as np
from scipy.signal import lfilter
from r44_fir_eq import Band, design, render, RATE, TAPS

def tone(hz,amp=.1,secs=1):
    t=np.arange(int(RATE*secs))/RATE
    return (amp*np.sin(2*np.pi*hz*t)).astype(np.float32)

def gain_db(y,x):
    y=y[4096:-4096].astype(float); x=x[4096:-4096].astype(float)
    return 20*np.log10(np.linalg.norm(y)/np.linalg.norm(x))

class FIRTests(unittest.TestCase):
    def test_peaking_gain_cut_and_boost(self):
        for hz in (250,500,1000,4000,12000):
            for db in (-9,9):
                with self.subTest(hz=hz,db=db):
                    x=tone(hz); y,r=render(x,[Band(hz,1,db)])
                    self.assertEqual(r['state'],'RENDERED');self.assertLess(abs(gain_db(y,x)-db),.5)
    def test_mature_iir_magnitude_but_distinct_phase(self):
        b=Band(1000,1,9); x=tone(650)
        A=10**(b.gain_db/40); w=2*np.pi*b.hz/RATE; a=np.sin(w)/(2*b.q); c=-2*np.cos(w)
        iir=lfilter([1+a*A,c,1-a*A],[1+a/A,c,1-a/A],x)
        y,r=render(x,[b]);self.assertEqual(r['state'],'RENDERED')
        self.assertLess(abs(gain_db(y,x)-gain_db(iir,x)),.15)
        self.assertGreater(np.linalg.norm(y[4096:-4096]-iir[4096:-4096])/np.linalg.norm(y[4096:-4096]),.05)
    def test_multiband_and_symmetry(self):
        bs=[Band(500,1,-6),Band(3500,1,6)]; h,e=design(bs)
        np.testing.assert_allclose(h,h[::-1],atol=1e-14);self.assertLess(e,.5)
        for f,sign in [(500,-1),(3500,1)]:
            x=tone(f); y,r=render(x,bs);self.assertEqual(r['state'],'RENDERED');self.assertGreater(sign*gain_db(y,x),4)
    def test_zero_exact_signed_zero(self):
        x=tone(440);x[0]=-0.; y,r=render(x,[Band(1000,1,0)])
        self.assertEqual(x.tobytes(),y.tobytes()); self.assertFalse(np.shares_memory(x,y));self.assertEqual(r['state'],'BYPASS')
    def test_output_headroom_abstention(self):
        x=tone(1000,.9); y,r=render(x,[Band(1000,1,12)])
        self.assertEqual(r['state'],'ABSTAIN');self.assertEqual(x.tobytes(),y.tobytes())
    def test_narrow_band_abstention(self):
        x=tone(250);y,r=render(x,[Band(250,4,-12)])
        self.assertEqual(r['state'],'ABSTAIN');self.assertTrue(r['reason'].startswith('FIR_RESPONSE_OUT_OF_SCOPE:'));self.assertEqual(x.tobytes(),y.tobytes())
    def test_input_unchanged(self):
        x=tone(1100);before=x.tobytes();y,r=render(x,[Band(1000,1,6)])
        self.assertEqual(x.tobytes(),before);self.assertEqual(x.shape,y.shape);self.assertEqual(y.dtype,np.float32)
        self.assertFalse(r['execution_authority']);self.assertEqual(r['quality'],'NOT_ASSESSED')
    def test_invalid_parameters(self):
        x=tone(440)
        for bs in ([],[Band(100,1,3)],[Band(500,0,3)],[Band(500,1,float('nan'))],[Band(True,1,3)],[Band(500,1,12),Band(600,1,12)]):
            with self.subTest(bs=bs), self.assertRaises(ValueError):render(x,bs)
        for a in (x.astype(float),x[:100],x[:,None],np.full_like(x,np.nan),x*20):
            with self.assertRaises(ValueError):render(a,[Band(500,1,3)])
        with self.assertRaises(ValueError):render(x,[Band(500,1,3)],rate=44100)
    def test_impulse_pre_ringing_is_real(self):
        x=np.zeros(RATE,dtype=np.float32);x[RATE//2]=.1
        y,r=render(x,[Band(1000,1,9)]);self.assertEqual(r['state'],'RENDERED')
        c=RATE//2;self.assertGreater(np.max(abs(y[c-100:c])),1e-5)
        np.testing.assert_allclose(y[c-100:c],y[c+1:c+101][::-1],atol=1e-7)
if __name__=='__main__':unittest.main()
