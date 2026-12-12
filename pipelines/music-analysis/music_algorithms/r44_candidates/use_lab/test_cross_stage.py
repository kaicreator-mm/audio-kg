import unittest,json,copy
import numpy as np
import cross_stage as c
import cross_stage_index as index
import workflows as w

class CrossStageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=c.run();cls.x,cls.s,cls.d,cls.n,cls.ar,cls.exc,cls.fs=c.fixture(0);cls.y,cls.stage,cls.tl=c.prepare('test',cls.x,cls.s,cls.d,cls.n);cls.plans=c.make_plans(0,cls.y,cls.stage,cls.ar,cls.exc,cls.fs)
    def test_replay(self):self.assertEqual(self.r,index.read('CROSS-STAGE-RESULTS.json'))
    def test_exact_translation(self):
        for p in self.plans:self.assertEqual(tuple(p['span']),tuple(a+1200 for a in p['source_span']))
        self.assertIsNone(c.translate(self.stage['gaps'],2000,20000))
    def test_changed_length_requires_observation(self):
        z=self.r['cases'][2];self.assertEqual(z['output']['shape'],[147600]);self.assertTrue(all(p['origin']=='output-observation' and p['source_span'] is None for p in z['plans']))
    def test_matching_model(self):
        for z in self.r['cases'][:3]:
            for n in z['final']['notes']:
                self.assertEqual(n['local']['selected'],'compensated');self.assertLess(n['output_shape_db'],.004);self.assertGreater(n['prior_shape_db'],1.)
    def test_exact_cores_and_exterior(self):
        x=self.x.copy();timed=self.y.copy();y,r,_=c.apply('test',self.x,self.y,self.stage,self.plans);mask=np.ones(len(y),bool)
        for a,b in (p['span'] for p in self.plans):mask[a:b]=False
        np.testing.assert_array_equal(y[mask],self.y[mask]);np.testing.assert_array_equal(self.x,x);np.testing.assert_array_equal(self.y,timed)
        for a,b in zip(self.s,self.d):np.testing.assert_array_equal(y[b-c.t.H-1:b+c.t.H+2],x[a-c.t.H-1:a+c.t.H+2])
    def test_mismatched_model_pitch_only(self):
        self.assertTrue(all(n['local']['selected']=='pitch-only' and n['local']['reason']=='MODEL_MISMATCH' for n in self.r['cases'][3]['final']['notes']))
    def test_stale_clock(self):self.assertEqual(self.r['cases'][4]['final']['reason'],'STALE_CLOCK');self.assertTrue(self.r['cases'][4]['timed_exact'])
    def test_upstream_refusal(self):self.assertTrue(self.r['cases'][5]['input_exact']);self.assertEqual(self.r['cases'][5]['final']['reason'],'TIMING_REFUSED')
    def test_unsafe_span(self):self.assertEqual(self.r['cases'][6]['final']['reason'],'UNSAFE_SPAN');self.assertTrue(self.r['cases'][6]['timed_exact'])
    def test_immutable_peak_preflight(self):
        z=self.r['cases'][7]['final'];self.assertEqual(z['reason'],'IMMUTABLE_CORE_PEAK');self.assertFalse(z['final_selected']);self.assertFalse(z['requested_final_cap_satisfied']);self.assertEqual(z['notes'],[])
        self.assertFalse(any(q['case']=='cross-stage-7' for q in self.r['vocal_calls']))
    def test_forged_translation(self):
        p=copy.deepcopy(self.plans);p[0]['span']=[a+1 for a in p[0]['span']];y,r,l=c.apply('test',self.x,self.y,self.stage,p);self.assertEqual(r['reason'],'UNBOUND_TRANSLATION');self.assertEqual(l.rows,[]);np.testing.assert_array_equal(y,self.y)
    def test_overlap(self):
        p=copy.deepcopy(self.plans[:1])*2;y,r,l=c.apply('test',self.x,self.y,self.stage,p);self.assertEqual(r['reason'],'OVERLAPPING_SPANS');self.assertEqual(l.rows,[])
    def test_staged_artifact_mutation(self):
        y=self.y.copy();y[10]+=.001
        with self.assertRaises(ValueError):c.apply('test',self.x,y,self.stage,self.plans)
    def test_wrong_observation_limitation(self):
        z=self.r['wrong_observation_control'];self.assertEqual(z['status'],'RENDERED');self.assertGreater(z['wrong_outside_intended_changed'],2000);self.assertEqual(z['correct_outside_intended_changed'],0)
    def test_experience(self):
        self.assertEqual(index.build(),index.read('CROSS-STAGE-EXPERIENCE.json'));self.assertFalse(index.query('output-clock')['execution_authority'])
    def test_perf_exact(self):
        p=index.read('CROSS-STAGE-PERFORMANCE.json');self.assertTrue(p['exact_pcm_and_receipts']);self.assertEqual(p['timing_calls'],[8,4]);self.assertEqual(p['vocal_calls'],[6,6])
if __name__=='__main__':unittest.main()
