import unittest
import numpy as np
from .r46_microtiming import digest
from .r46_timing_context import seal,plan_generated,compare_generated
from .test_r46_microtiming import fixture

class ContextTests(unittest.TestCase):
    def setUp(self):
        self.x=fixture()
        self.c=dict(source_sha256=digest(self.x),clock_id='native',support=[9600,86400],protected=[[0,9600],[86400,96000]],beat_state='EXPLICIT_ANCHORS',beat_anchors=[48000],events=[dict(source=30000,beat=48000,reference_offset=-16080),dict(source=66000,beat=48000,reference_offset=16560)],role='GENERATED_EXPLICIT_CONTEXT',intent='RELATIVE_MICROTIMING')
    def plan(self,**kw):
        return plan_generated(self.x,self.c,seal(self.c),authorize_context=lambda *a:True,generated_dev=True,**kw)
    def test_plan(self):
        q=self.plan();self.assertEqual(q['state'],'PLAN_GENERATED',q)
        self.assertEqual(q['anchors'],[[30000,31920],[48000,48000],[66000,64560]])
    def test_compare(self):
        y,q=compare_generated(self.x,self.c,seal(self.c),authorize_context=lambda *a:True,authorize_curve=lambda r:True,generated_dev=True)
        self.assertEqual(q['state'],'RENDERED_GENERATED',q)
        self.assertEqual(len(q['options']),2)
        self.assertEqual(y[47519:48482].tobytes(),self.x[47519:48482].tobytes())
        self.assertEqual(y[:9600].tobytes(),self.x[:9600].tobytes())
        self.assertEqual(y[86400:].tobytes(),self.x[86400:].tobytes())
        for o in q['options']:print('route',o['route'],o['render']['state'],o['measurement'])
        print('selected',q['selected'])
    def test_unknown(self):
        self.c['beat_state']='PERIODICITY_ONLY';self.assertEqual(self.plan()['reason'],'UNKNOWN_BEAT_PHASE')
    def test_pin(self):
        self.assertEqual(plan_generated(self.x,self.c,'bad',authorize_context=lambda *a:True,generated_dev=True)['reason'],'CONTEXT_PIN')
    def test_conflict(self):
        self.c['events'][0]['source']=47800;self.c['events'][0]['reference_offset']=-100
        self.assertEqual(self.plan()['reason'],'ANCHOR_CONFLICT')
    def test_bound(self):
        self.c['events'][0]['reference_offset']=-12000
        self.assertEqual(self.plan()['reason'],'EDIT_BOUND')
    def test_authority(self):
        self.assertEqual(plan_generated(self.x,self.c,seal(self.c),authorize_context=lambda *a:False,generated_dev=True)['reason'],'CONTEXT_AUTHORITY')
    def test_route_refusal(self):
        y,q=compare_generated(self.x,self.c,seal(self.c),authorize_context=lambda *a:True,authorize_curve=lambda r:False,generated_dev=True)
        self.assertEqual(q['reason'],'NO_ELIGIBLE_ROUTE');self.assertEqual(y.tobytes(),self.x.tobytes())
if __name__=='__main__':unittest.main()
