import unittest
import numpy as np
from .r45_expression import NoteObservation,extract
from .r46_relative_dynamics import render_relative_generated
from music_algorithms.r46_expression_dynamics import _hash

def fixture():
    n=96000;t=np.arange(n)/48000
    x=(.2*np.sin(2*np.pi*220*t)).astype("<f4")
    samples=tuple(range(480,95521,2400))
    rows=tuple((k,220.,float(np.sqrt(np.mean(x[k-240:k+240].astype(float)**2)))) for k in samples)
    target=extract(NoteObservation("target",_hash(x),"native","family","A",0,n,0,rows))
    return x,target

def guide(target,amp=1.8,base=.5,key="b",alignment="A"):
    t=target.source;ks=[v[0] for v in t.frames]
    rows=tuple((k,330.,float(base*10**(amp*np.sin(2*np.pi*(k-ks[0])/(ks[-1]-ks[0]))/20))) for k in ks)
    return extract(NoteObservation("guide",key*64,"clock-"+key,"family",alignment,t.start,t.stop,t.anchor,rows))

class RelativeTests(unittest.TestCase):
    def setUp(self):self.x,self.t=fixture()
    def entry(self,g):return (g,g.source.clock_id,[1.]*21)
    def call(self,gs,**kw):
        a=dict(clock_id="native",protected=((0,480),(95000,96000)),strength=1.,
               authorize_pair=lambda g,t:True,authorize_curve=lambda q:True,generated_dev=True)
        # Use actual last observed sample, not a guessed final boundary.
        a["protected"]=((0,self.t.source.frames[0][0]),(self.t.source.frames[-1][0]+1,len(self.x)))
        a.update(kw);return render_relative_generated(self.x,self.t,gs,**a)
    def test_actual_relative(self):
        y,r=self.call([self.entry(guide(self.t)),self.entry(guide(self.t,amp=1.5,base=.3,key="c"))])
        self.assertEqual(r["state"],"RENDERED_GENERATED",r)
        self.assertLess(r["relative_error_after_db"],r["relative_error_before_db"]*.35)
        self.assertLess(r["baseline_drift_db"],.25)
        self.assertEqual(r["pitch_control"],"NOT_APPLIED")
        self.assertEqual(r["timing_control"],"NOT_APPLIED")
        self.assertTrue(np.array_equal(np.signbit(self.x),np.signbit(y)))
        a,b=self.t.source.frames[0][0],self.t.source.frames[-1][0]+1
        self.assertEqual(self.x[:a].tobytes(),y[:a].tobytes());self.assertEqual(self.x[b:].tobytes(),y[b:].tobytes())
        self.assertEqual(y.shape,self.x.shape)
        print("relative",r["relative_error_before_db"],r["relative_error_after_db"],"baseline drift",r["baseline_drift_db"],"fit",r["curve_approximation_db"])
    def test_conflict(self):
        y,r=self.call([self.entry(guide(self.t,amp=2.)),self.entry(guide(self.t,amp=-2.,key="c"))])
        self.assertEqual(r["reason"],"FUSION_REFUSED");self.assertEqual(r["fusion"]["reason"],"REFERENCE_CONFLICT")
        self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_target_rms(self):
        t=self.t.source
        altered=extract(NoteObservation(t.role,t.source_sha256,t.clock_id,t.family,t.alignment_id,t.start,t.stop,t.anchor,tuple((k,f,r*1.2) for k,f,r in t.frames)))
        y,r=render_relative_generated(self.x,altered,[],clock_id="native",protected=(),strength=1.,authorize_pair=lambda *a:True,authorize_curve=lambda q:True,generated_dev=True)
        self.assertEqual(r["reason"],"TARGET_RMS_MISMATCH")
    def test_protected(self):
        y,r=self.call([self.entry(guide(self.t))],protected=((20000,22000),))
        self.assertEqual(r["reason"],"CURVE_REFUSED");self.assertEqual(r["backend"]["reason"],"PROTECTED_CURVE_CONFLICT")
        self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_no_reference(self):
        y,r=self.call([]);self.assertEqual(r["state"],"NO_CHANGE");self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_denied_pair(self):
        y,r=self.call([self.entry(guide(self.t))],authorize_pair=lambda *a:False)
        self.assertEqual(r["reason"],"FUSION_REFUSED")
    def test_denied_curve(self):
        y,r=self.call([self.entry(guide(self.t))],authorize_curve=lambda q:False)
        self.assertEqual(r["reason"],"CURVE_REFUSED");self.assertEqual(r["backend"]["reason"],"AUTHORITY")
    def test_zero_strength(self):
        y,r=self.call([self.entry(guide(self.t))],strength=0)
        self.assertEqual(r["state"],"NO_CHANGE");self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_wrong_clock_scope(self):
        self.assertEqual(self.call([],clock_id="wrong")[1]["reason"],"TARGET_BINDING")
        self.assertEqual(self.call([],generated_dev=False)[1]["reason"],"GENERATED_SCOPE_REQUIRED")
if __name__=="__main__":unittest.main()
