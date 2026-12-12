import unittest
import numpy as np
from render_support import inverse_tremolo,smoothed_reference_eq,correlation_crossfade,linked_lookahead_limit,calibrated_baseline,_future_peak,_future_peak_reference
from scipy import signal

def tone(f=440,n=48000,a=.2):return (a*np.sin(2*np.pi*f*np.arange(n)/48000)).astype(np.float32)
def rmse(x,y):return float(np.sqrt(np.mean((x.astype(float)-y)**2)))
def colored(seed=1):
    x=np.random.default_rng(seed).normal(0,.05,48000);return x.astype(np.float32),signal.lfilter([1,.6],[1],x).astype(np.float32)
def shape_error(x,y):
    _,p=signal.welch(x,48000,nperseg=2048);_,q=signal.welch(y,48000,nperseg=2048);d=10*np.log10(np.maximum(p[9:342],1e-15)/np.maximum(q[9:342],1e-15));return float(np.sqrt(np.mean((d-np.median(d))**2)))
def baseline_case():
    n=48000;spans=[(0,480),(23760,24240),(47520,48000)];truth=tone(n=n);base=np.interp(np.arange(n),[239.5,23999.5,47759.5],[.04,-.02,.07]);
    for a,b in spans:truth[a:b]=0
    return truth,(truth+base).astype(np.float32),spans
class RenderSupportTests(unittest.TestCase):
    def test_tremolo(self):
        for f in [3,5,7]:
            truth=tone();x=(truth*(1+.3*np.sin(2*np.pi*f*np.arange(len(truth))/48000))).astype(np.float32);r=inverse_tremolo(x,f,.3);self.assertEqual(r.status,'RENDERED');self.assertLess(rmse(r.audio,truth),1e-7)
    def test_tremolo_wrong(self):
        x=tone();r=inverse_tremolo(x,5,.3);self.assertGreater(rmse(r.audio,x),.02);self.assertTrue(np.array_equal(inverse_tremolo(x,5,0).audio,x))
    def test_tremolo_cap(self):
        x=tone();r=inverse_tremolo(x,5,.6,max_boost_db=2);self.assertGreater(r.detail['capped_frames'],0);self.assertLessEqual(r.detail['max_gain'],10**.1)
    def test_reference(self):
        for s in [1,2,3]:
            x,y=colored(s);r=smoothed_reference_eq(x,y);self.assertEqual(r.status,'RENDERED');self.assertLess(shape_error(r.audio,y),shape_error(x,y))
    def test_reference_refuse(self):
        x=tone();self.assertEqual(smoothed_reference_eq(x,np.zeros_like(x)).status,'ABSTAIN');self.assertTrue(np.array_equal(smoothed_reference_eq(x,x,0).audio,x))
    def test_join(self):
        x=tone(400);right=x.copy();r=correlation_crossfade(x,right,480);self.assertEqual(r.status,'RENDERED');self.assertEqual(len(r.audio),95520);self.assertTrue(np.array_equal(r.audio[:47520],x[:47520]));self.assertTrue(np.array_equal(r.audio[48000:],right[480:]));
    def test_antiphase(self):
        x=tone(n=48000);right=x.copy();right[:480]=-x[-480:];r=correlation_crossfade(x,right);self.assertEqual(r.reason,'ANTIPHASE');self.assertTrue(np.array_equal(r.audio,x))
    def test_join_coherent(self):
        x=tone();right=x.copy();right[:480]=x[-480:];r=correlation_crossfade(x,right);np.testing.assert_allclose(r.audio[47520:48000],x[-480:],atol=3e-8)
    def test_limiter(self):
        x=np.stack((tone(a=.9),tone(733,a=.3)),axis=1);r=linked_lookahead_limit(x,-6);self.assertEqual(r.status,'RENDERED');self.assertLessEqual(np.max(np.abs(r.audio)),10**(-6/20)+1e-7);np.testing.assert_allclose(r.audio[:,0]*x[:,1],r.audio[:,1]*x[:,0],atol=4e-8)
    def test_limiter_negative(self):
        x=tone(a=.1);x[24000]=.95;r=linked_lookahead_limit(x,-6);self.assertLess(abs(r.audio[23995]),abs(x[23995]));self.assertTrue(np.array_equal(r.audio[:23760],x[:23760]))
    def test_future_peak(self):
        for n in [1,11,601]:
            p=np.random.default_rng(n).random(n);np.testing.assert_array_equal(_future_peak(p,24),_future_peak_reference(p,24))
    def test_baseline(self):
        truth,x,s=baseline_case();r=calibrated_baseline(x,s);self.assertEqual(r.status,'RENDERED');self.assertLess(rmse(r.audio,truth),.0003)
    def test_baseline_refusal(self):
        x=tone();r=calibrated_baseline(x,[(0,480),(10000,10480)]);self.assertEqual(r.status,'ABSTAIN');self.assertTrue(np.array_equal(x,r.audio))
    def test_baseline_wrong(self):
        x=np.full(48000,.05,np.float32);r=calibrated_baseline(x,[(0,480),(47520,48000)]);self.assertGreater(rmse(r.audio,x),.049)
    def test_composition(self):
        truth,x,s=baseline_case();x=(x*(1+.1*np.sin(2*np.pi*5*np.arange(len(x))/48000))).astype(np.float32);a=inverse_tremolo(x,5,.1);b=calibrated_baseline(a.audio,s);self.assertEqual(b.status,'RENDERED');self.assertLess(rmse(b.audio,truth),.0003)
    def test_input_bounds(self):
        with self.assertRaises(ValueError):inverse_tremolo(tone().astype(float),5,.3)
        with self.assertRaises(ValueError):correlation_crossfade(tone(),tone(),0)
        with self.assertRaises(ValueError):linked_lookahead_limit(tone(),lookahead_half_frames=0)
        with self.assertRaises(ValueError):calibrated_baseline(tone(),[(500,1000),(700,1200)])
if __name__=='__main__':unittest.main()
