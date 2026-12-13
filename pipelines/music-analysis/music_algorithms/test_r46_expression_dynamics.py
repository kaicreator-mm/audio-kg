import unittest
import numpy as np
from .r46_expression_dynamics import shape_generated,_hash

K=[(4800,0),(19200,2),(33600,-2),(43200,0),(52800,0),(67200,2),(81600,-2),(91199,0)]
def fixture(amp=.2):
    t=np.arange(96000)/48000
    x=(amp*np.sin(2*np.pi*220*t)).astype("<f4")
    x[45200:50800]=0
    return x

class DynamicsTest(unittest.TestCase):
    def call(self,x,**kw):
        a=dict(support=(4800,91200),knots=K,protected=((0,4800),(43200,52800),(91200,96000)),
            clock_id="native",expected_sha256=_hash(x),authorize_curve=lambda q:True,generated_dev=True)
        a.update(kw);return shape_generated(x,**a)
    def test_phrase_curve(self):
        x=fixture();y,r=self.call(x)
        self.assertEqual(r["state"],"RENDERED_GENERATED",r)
        self.assertEqual(x.shape,y.shape)
        for a,b in ((0,4800),(43200,52800),(91200,96000)):self.assertEqual(x[a:b].tobytes(),y[a:b].tobytes())
        # Independent RMS measurements centered around the two target knots.
        db=lambda a,b:float(20*np.log10(np.linalg.norm(y[a:b].astype(float))/np.linalg.norm(x[a:b].astype(float))))
        pos,neg=db(18720,19680),db(33120,34080)
        self.assertGreater(pos,1.95);self.assertLess(neg,-1.95)
        self.assertLess(r["max_window_error_db"],.02);self.assertLessEqual(r["max_slew_db_per_sec"],24)
        self.assertTrue(np.array_equal(np.signbit(x),np.signbit(y)))
        print("phrase",pos,neg,"slew",r["max_slew_db_per_sec"],"measurement_error",r["max_window_error_db"])
    def test_protected_conflict(self):
        x=fixture();y,r=self.call(x,protected=((19000,19400),))
        self.assertEqual(r["reason"],"PROTECTED_CURVE_CONFLICT");self.assertEqual(x.tobytes(),y.tobytes())
    def test_slew(self):
        x=fixture();self.assertEqual(self.call(x,knots=[(4800,0),(7200,3),(91199,0)])[1]["reason"],"CURVE_SLEW")
    def test_bound(self):
        x=fixture();self.assertEqual(self.call(x,knots=[(4800,0),(48000,4),(91199,0)])[1]["reason"],"CURVE_BOUNDS")
    def test_peak(self):
        x=fixture(.9);y,r=self.call(x)
        self.assertEqual(r["reason"],"FINAL_PEAK");self.assertEqual(x.tobytes(),y.tobytes())
    def test_neutral(self):
        x=fixture();y,r=self.call(x,knots=[(4800,0),(91199,0)])
        self.assertEqual(r["state"],"NO_CHANGE");self.assertEqual(x.tobytes(),y.tobytes())
    def test_missing_intent(self):
        x=fixture();self.assertEqual(self.call(x,knots=None)[1]["reason"],"EXPLICIT_INTENT_REQUIRED")
    def test_authority_binding_scope(self):
        x=fixture()
        self.assertEqual(self.call(x,authorize_curve=lambda q:False)[1]["reason"],"AUTHORITY")
        self.assertEqual(self.call(x,expected_sha256="bad")[1]["reason"],"SOURCE_OR_CLOCK")
        self.assertEqual(self.call(x,generated_dev=False)[1]["reason"],"GENERATED_SCOPE_REQUIRED")
if __name__=="__main__":unittest.main()
