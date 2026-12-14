import unittest
from unittest.mock import patch
import numpy as np
from .r46_microtiming import digest,generated_clock,render_generated
from .r46_timing_context import seal,plan_generated,compare_generated
from .test_r46_microtiming import fixture

class ContextTests(unittest.TestCase):
    def setUp(self):
        self.x=fixture()
        self.c=dict(source_sha256=digest(self.x),clock_id=generated_clock(self.x,48000),rate=48000,support=[9600,86400],protected=[[0,9600],[86400,96000]],beat_state='EXPLICIT_ANCHORS',beat_anchors=[48000],events=[dict(source=30000,beat=48000,reference_offset=-16080),dict(source=66000,beat=48000,reference_offset=16560)],role='GENERATED_EXPLICIT_CONTEXT',intent='RELATIVE_MICROTIMING')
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
    def test_rate_clock(self):
        self.assertEqual(self.plan()['rate'],48000)
        self.c['rate']=44100;self.c['clock_id']=generated_clock(self.x,44100)
        self.assertEqual(self.plan()['reason'],'SAMPLE_RATE')
        self.c['rate']=48000
        self.assertEqual(self.plan()['reason'],'CLOCK_BINDING')
    def test_context_exception(self):
        def fail(*a):raise RuntimeError('injected context failure')
        y,q=compare_generated(self.x,self.c,seal(self.c),authorize_context=fail,authorize_curve=lambda r:True,generated_dev=True)
        self.assertEqual(q['reason'],'CONTEXT_AUTHORITY');self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_one_route_exception(self):
        original=self.x.tobytes()
        def backend(x,**kw):
            if kw['route']=='WSOLA':
                x[:]=0
                raise RuntimeError('injected WSOLA failure')
            return render_generated(x,**kw)
        with patch('music_algorithms.r46_timing_context.render_generated',side_effect=backend):
            y,q=compare_generated(self.x,self.c,seal(self.c),authorize_context=lambda *a:True,authorize_curve=lambda r:True,generated_dev=True)
        self.assertEqual(q['state'],'RENDERED_GENERATED');self.assertEqual(q['selected'],'PV')
        self.assertEqual(q['options'][0]['exception_stage'],'RENDER')
        self.assertEqual(self.x.tobytes(),original)
    def test_both_route_exceptions(self):
        original=self.x.tobytes()
        def backend(x,**kw):x[:]=0;raise RuntimeError('injected backend failure')
        with patch('music_algorithms.r46_timing_context.render_generated',side_effect=backend):
            y,q=compare_generated(self.x,self.c,seal(self.c),authorize_context=lambda *a:True,authorize_curve=lambda r:True,generated_dev=True)
        self.assertEqual(q['reason'],'NO_ELIGIBLE_ROUTE')
        self.assertEqual([o['exception_stage'] for o in q['options']],['RENDER','RENDER'])
        self.assertEqual(y.tobytes(),original);self.assertEqual(self.x.tobytes(),original)
    def test_assess_exception(self):
        original=self.x.tobytes()
        def fail(x,y,plan):x[:]=0;y[:]=0;raise RuntimeError('injected evaluator failure')
        with patch('music_algorithms.r46_timing_context.assess',side_effect=fail):
            y,q=compare_generated(self.x,self.c,seal(self.c),authorize_context=lambda *a:True,authorize_curve=lambda r:True,generated_dev=True)
        self.assertEqual(q['reason'],'NO_ELIGIBLE_ROUTE')
        self.assertEqual([o['exception_stage'] for o in q['options']],['ASSESS','ASSESS'])
        self.assertEqual(y.tobytes(),original);self.assertEqual(self.x.tobytes(),original)
if __name__=='__main__':unittest.main()
