import unittest
import numpy as np
from vocal_harmonic_envelope import describe,SIZE,RATE
class HarmonicEnvelopeTests(unittest.TestCase):
    def setUp(self):
        t=np.arange(SIZE)/RATE
        self.x=np.array([sum(np.sin(2*np.pi*k*p*t)/k for k in range(1,6)) for p in (400,500,600)])
        self.p=[400,500,600]
    def test_gain(self):
        a=describe(self.x,self.p);b=describe(self.x*np.array([.1,2,3])[:,None],self.p)
        np.testing.assert_allclose(a['log_envelope'],b['log_envelope'],atol=1e-10)
    def test_support(self):
        a=describe(self.x,self.p);self.assertEqual(a['frames'],3);self.assertEqual(a['pitch_span_hz'],200);self.assertEqual(a['support'][0]['state'],'SPARSE_OR_OUTSIDE')
    def test_silence(self):self.assertIsNone(describe(np.zeros((1,SIZE)),[400]))
    def test_pitch(self):
        with self.assertRaises(ValueError):describe(self.x,[0,500,600])
    def test_nonfinite(self):
        x=self.x.copy();x[0,0]=np.nan
        with self.assertRaises(ValueError):describe(x,self.p)
    def test_bounded(self):
        with self.assertRaises(ValueError):describe(np.tile(self.x,(3,1)),self.p*3)
    def test_fixed_pitch(self):
        a=describe(np.tile(self.x[0],(3,1)),[400]*3);self.assertEqual(a['pitch_span_hz'],0);self.assertTrue(any(x['state']=='SPARSE_OR_OUTSIDE' for x in a['support']))
