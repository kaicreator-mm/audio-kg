import unittest
import numpy as np
from r44_peak_compressor import compress, Settings, RATE, _target, _ballistics

class PeakTests(unittest.TestCase):
    def test_ratio_identity(self):
        x=np.array([-.0,.9,-.8],np.float32); y,r=compress(x,settings=Settings(ratio=1)); self.assertEqual(x.tobytes(),y.tobytes()); self.assertIsNot(x,y); self.assertEqual(r['state'],'IDENTITY_RATIO')
    def test_below_knee_identity(self):
        x=np.array([-.0,.01,-.01],np.float32); y,r=compress(x); self.assertEqual(x.tobytes(),y.tobytes()); self.assertEqual(r['state'],'IDENTITY_BELOW_KNEE')
    def test_static_hard_knee(self):
        x=np.full(RATE,.5,np.float32); s=Settings(threshold_db=-20,ratio=4,knee_db=0); y,r=compress(x,settings=s); expected=-20+(20*np.log10(.5)+20)/4; self.assertAlmostEqual(20*np.log10(float(y[-1])),expected,places=5)
    def test_soft_knee_independent(self):
        s=Settings(threshold_db=-20,ratio=4,knee_db=8); db=np.array([-30,-24,-22,-20,-18,-16,-10.]); actual=_target(10**(db/20),s); np.testing.assert_allclose(actual,[0,0,.1875,.75,1.6875,3,7.5],atol=1e-12)
    def test_attack(self):
        s=Settings(threshold_db=-20,ratio=4,knee_db=0,attack_ms=10,hold_ms=0); x=np.full(RATE,.5,np.float32); y,_=compress(x,settings=s); reduction=-20*np.log10(float(y[479]/x[479])); target=(20*np.log10(.5)+20)*.75; self.assertAlmostEqual(reduction,target*(1-np.exp(-1)),places=5)
    def test_release(self):
        s=Settings(threshold_db=-20,ratio=4,knee_db=0,attack_ms=1,release_ms=100,hold_ms=0); x=np.r_[np.full(RATE,.5),np.full(RATE,.01)].astype(np.float32); y,_=compress(x,settings=s); before=-20*np.log10(float(y[RATE-1]/x[RATE-1])); after=-20*np.log10(float(y[RATE+4799]/x[RATE+4799])); self.assertAlmostEqual(after,before/np.e,places=5)
    def test_causal_window(self):
        x=np.full(1000,.01,np.float32); x[200]=.9; y,r=compress(x,settings=Settings(hold_ms=2,attack_ms=.1,knee_db=0)); self.assertEqual(x[:200].tobytes(),y[:200].tobytes()); self.assertLess(abs(y[200]),.9); self.assertEqual(r['detector_window_frames'],97); self.assertLess(y[296]/x[296],y[200]/x[200]); self.assertGreater(y[298]/x[298],y[296]/x[296])
    def test_stereo_link(self):
        t=np.arange(RATE)/RATE; x=np.stack([.8*np.sin(2*np.pi*1000*t),.03*np.cos(2*np.pi*500*t)],axis=1).astype(np.float32); y,_=compress(x); mask=np.min(np.abs(x),axis=1)>.001; np.testing.assert_allclose(y[mask,0]/x[mask,0],y[mask,1]/x[mask,1],atol=2e-7); self.assertEqual(y.shape,x.shape)
    def test_no_amplification_immutable(self):
        x=np.random.default_rng(44).uniform(-1,1,(4000,2)).astype(np.float32); b=x.tobytes(); y,r=compress(x); self.assertEqual(b,x.tobytes()); self.assertTrue(np.all(np.abs(y)<=np.abs(x))); self.assertTrue(np.isfinite(y).all()); self.assertEqual(r['quality'],'NOT_ASSESSED'); self.assertFalse(r['execution_authority'])
    def test_chunk_boundary(self):
        import math
        s=Settings(); target=np.random.default_rng(9).uniform(0,20,140000)
        a=-math.expm1(-1/(RATE*s.attack_ms/1000)); r=-math.expm1(-1/(RATE*s.release_ms/1000)); state=0.; expected=[]
        for v in target.tolist():
            state+=(a if v>state else r)*(v-state); expected.append(state)
        np.testing.assert_array_equal(_ballistics(target,s),expected)
    def test_validation(self):
        x=np.ones(16,np.float32); bad=[(x.astype(np.float64),RATE,Settings()),(np.array([np.nan],np.float32),RATE,Settings()),(np.array([1.1],np.float32),RATE,Settings()),(x,44100,Settings()),(x,RATE,Settings(ratio=True)),(x,RATE,Settings(attack_ms=0)),(x,RATE,Settings(knee_db=float('inf'))),(np.ones((5,3),np.float32),RATE,Settings()),(x,RATE,Settings(hold_ms=-1)),(x[:0],RATE,Settings())];
        for a,b,c in bad:
            with self.subTest(c=c),self.assertRaises(ValueError): compress(a,b,c)
    def test_short_peak_not_limiter(self):
        x=np.array([1.],np.float32); y,_=compress(x,settings=Settings(attack_ms=100,threshold_db=-30,knee_db=0)); self.assertGreater(float(y[0]),.99)
    def test_determinism_and_mono_matrix(self):
        x=np.random.default_rng(4).uniform(-.7,.7,4096).astype(np.float32); y,r=compress(x); z,q=compress(x[:,None]); self.assertEqual(y.tobytes(),z[:,0].tobytes()); self.assertEqual(r,q)

if __name__=='__main__': unittest.main()
