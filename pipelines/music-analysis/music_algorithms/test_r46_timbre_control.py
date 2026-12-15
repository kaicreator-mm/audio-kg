import unittest
import numpy as np
from .r46_timbre_control import restore_generated,_hash

def fixture(f=220):
    t=np.arange(48000)/48000
    ref=.34*np.cos(2*np.pi*220*t)+.10*np.cos(2*np.pi*660*t)+.08*np.cos(2*np.pi*1100*t)
    x=.34*np.cos(2*np.pi*f*t)+(.04+.02*np.sin(2*np.pi*2*t))*np.cos(2*np.pi*3*f*t)+.04*np.cos(2*np.pi*5*f*t)
    return x.astype("<f4"),ref.astype("<f4")

class TimbreTests(unittest.TestCase):
    def call(self,x,r,**kw):
        a=dict(support=(4800,43200),protected=((0,4800),(43200,48000)),clock_id="native",
               expected_hashes=(_hash(x),_hash(r)),authorize_pair=lambda *args:True,generated_dev=True)
        a.update(kw);return restore_generated(x,r,**a)
    def test_actual_time_varying(self):
        x,r=fixture();y,q=self.call(x,r)
        self.assertEqual(q["state"],"RENDERED_GENERATED",q)
        self.assertLess(q["mean_after_db"],q["mean_before_db"])
        self.assertLessEqual(q["worst_after_db"],q["worst_before_db"]+1e-6)
        self.assertLessEqual(q["max_eq_gain_db"],3)
        self.assertEqual(x[:4800].tobytes(),y[:4800].tobytes())
        self.assertEqual(x[43200:].tobytes(),y[43200:].tobytes())
        self.assertEqual(x.shape,y.shape)
        self.assertEqual(x[4800],y[4800]);self.assertEqual(x[43199],y[43199])
        print("envelope",q["mean_before_db"],q["mean_after_db"],"worst",q["worst_before_db"],q["worst_after_db"])
    def test_wrong_pitch(self):
        x,r=fixture(250);y,q=self.call(x,r)
        self.assertEqual(q["reason"],"REFERENCE_F0_OR_ACTIVITY_CONFLICT")
        self.assertEqual(x.tobytes(),y.tobytes())
    def test_protected(self):
        x,r=fixture();y,q=self.call(x,r,protected=((10000,11000),))
        self.assertEqual(q["reason"],"PROTECTED")
        self.assertEqual(x.tobytes(),y.tobytes())
    def test_identity(self):
        x,r=fixture();y,q=self.call(x,x)
        self.assertEqual(q["state"],"NO_CHANGE");self.assertEqual(x.tobytes(),y.tobytes())
    def test_zero_strength(self):
        x,r=fixture();y,q=self.call(x,r,strength=0)
        self.assertEqual(q["state"],"NO_CHANGE");self.assertEqual(x.tobytes(),y.tobytes())
    def test_denied(self):
        x,r=fixture();y,q=self.call(x,r,authorize_pair=lambda *a:False)
        self.assertEqual(q["reason"],"PAIR_AUTHORITY")
    def test_binding(self):
        x,r=fixture();self.assertEqual(self.call(x,r,expected_hashes=("x","r"))[1]["reason"],"SOURCE_BINDING")
    def test_scope(self):
        x,r=fixture();self.assertEqual(self.call(x,r,generated_dev=False)[1]["reason"],"GENERATED_SCOPE_REQUIRED")
if __name__=="__main__":unittest.main()
