import unittest
import numpy as np
from .r45_expression import NoteObservation, extract
from .r46_reference_fusion import fuse_generated

def desc(role, key, amp, center=220, alignment="A", start=0):
    t=np.arange(1200,48000,1200)
    frames=tuple((int(start+i),float(center*2**(amp*np.sin(2*np.pi*i/48000)/1200)),.2) for i in t)
    return extract(NoteObservation(role,key*64,"clock-"+key,"family",alignment,start,start+48000,start,frames))

class FusionTest(unittest.TestCase):
    def setUp(self):
        self.t=desc("target","a",0)
        self.g=desc("guide","b",15,330)
        self.h=desc("guide","c",20,180)
    def entry(self,g,w=None):
        return (g,g.source.clock_id,[1.]*21 if w is None else w)
    def call(self,guides,**kw):
        args=dict(expected_target_clock=self.t.source.clock_id,authorize_pair=lambda g,t:True,generated_dev=True)
        args.update(kw)
        return fuse_generated(self.t,guides,**args)
    def test_consensus(self):
        r=self.call([self.entry(self.g),self.entry(self.h)])
        self.assertEqual(r["state"],"CANDIDATE",r)
        self.assertFalse(r["execution_authority"])
        self.assertEqual(r["target_center_hz"],self.t.center_hz)
        self.assertAlmostEqual(np.median(r["pitch_delta_cents"]),0.,places=7)
        self.assertGreater(max(r["pitch_delta_cents"]),14)
        self.assertLess(max(r["pitch_delta_cents"]),21)
        print("consensus amplitude",max(r["pitch_delta_cents"]),"target",r["target_center_hz"])
    def test_weights(self):
        a=self.call([self.entry(self.g),self.entry(self.h,[.2]*21)])
        b=self.call([self.entry(self.g,[.2]*21),self.entry(self.h)])
        self.assertEqual(a["state"],"CANDIDATE")
        self.assertEqual(b["state"],"CANDIDATE")
        self.assertLess(max(a["pitch_delta_cents"]),max(b["pitch_delta_cents"]))
    def test_conflict(self):
        g=desc("guide","d",-20)
        self.assertEqual(self.call([self.entry(self.h),self.entry(g)])["reason"],"REFERENCE_CONFLICT")
    def test_duplicate(self):
        self.assertEqual(self.call([self.entry(self.g),self.entry(self.g)])["reason"],"DUPLICATE_SOURCE_OR_CLOCK")
    def test_gap(self):
        w=[1.]*21;w[7]=0
        self.assertEqual(self.call([self.entry(self.g,w)])["reason"],"UNCOVERED_REGION")
    def test_missing(self):
        self.assertEqual(self.call([])["state"],"NO_REFERENCE")
    def test_denied(self):
        self.assertEqual(self.call([self.entry(self.g)],authorize_pair=lambda g,t:False)["reason"],"PAIR_BLOCKED")
    def test_wrong_alignment(self):
        g=desc("guide","d",15,alignment="B")
        self.assertEqual(self.call([self.entry(g)])["reason"],"GUIDE_BINDING")
    def test_strength_zero(self):
        self.assertEqual(self.call([self.entry(self.g)],strength=0)["state"],"NO_CHANGE")
    def test_no_scope(self):
        self.assertEqual(self.call([self.entry(self.g)],generated_dev=False)["reason"],"GENERATED_SCOPE_REQUIRED")
    def test_wrong_clock(self):
        self.assertEqual(self.call([(self.g,"wrong",[1.]*21)])["reason"],"GUIDE_BINDING")
    def test_bad_weights(self):
        self.assertEqual(self.call([self.entry(self.g,[float("nan")]*21)])["reason"],"INVALID_WEIGHTS")

if __name__=="__main__":
    unittest.main()
