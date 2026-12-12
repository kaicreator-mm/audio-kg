import copy,json,unittest
import numpy as np
import quality as q
import quality_index as ix
import workflows as w
class QualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=q.run();cls.by={c['case']:c for c in cls.r['cases']}
    def test_exact_replay(self):self.assertEqual(self.r,json.loads((q.HERE/'QUALITY-RESULTS.json').read_text()))
    def test_counts(self):self.assertEqual(len(self.r['cases']),12);self.assertEqual(len(self.r['calls']),60);self.assertEqual(len(self.r['unique_algorithms']),8);self.assertFalse(self.r['execution_authority'])
    def test_budget_contracts(self):
        for i in range(3):
            c=self.by[f'budget-{i}'];a,b=[c['variants'][k] for k in ('fixed','bounded')];self.assertEqual(a['budget']['gains'][0],1.);self.assertGreaterEqual(b['budget']['gains'][0],.95);self.assertLessEqual(b['budget']['gains'][0],1.);self.assertLess(a['selected']['retention'],c['prior']['retention']);self.assertGreater(b['selected']['retention'],c['prior']['retention'])
            for v in (a,b):self.assertLessEqual(v['selected']['grid16'],.4);self.assertGreaterEqual(v['budget']['gains'][1],.05);self.assertLessEqual(v['budget']['gains'][1],.5);self.assertLess(v['budget']['iterations'],32)
    def test_no_feasible(self):
        for i,reason in [(3,'NO_FEASIBLE_BUDGET'),(4,'FOREGROUND_OVER_BUDGET')]:
            for v in self.by[f'budget-{i}']['variants'].values():self.assertIsNone(v['selected']);self.assertEqual(v['budget']['reason'],reason)
    def test_band_partition(self):
        x=(w.tone(500,.22)+w.tone(3000,.2)).astype('f4');a,b=q.split_band(x,475,525);np.testing.assert_allclose(a+b,x,atol=1e-16);self.assertAlmostEqual(w.amp(a,500),.22,places=7);self.assertLess(w.amp(a,3000),1e-8)
    def test_budget_render_reconstruct(self):
        lead=w.tone(500,.32).astype('f4');bg=(w.tone(500,.22)+w.tone(3000,.2)).astype('f4');y,d=q.mix_budget(lead,bg,(475,525),min_lead=.95);a,b=q.split_band(bg,475,525);g=d['gains'];np.testing.assert_array_equal(y,(lead.astype(float)*g[0]+a*g[1]+b*g[2]).astype('f4'));self.assertLessEqual(w.grid(y),.4);self.assertGreaterEqual(g[2],.4)
    def test_shared_preprocess_exact(self):
        for f in (375.,500.,625.):
            lead=w.tone(f,.32).astype('f4');bg=(w.tone(f,.22)+w.tone(3000,.2)).astype('f4');band=(f-25,f+25)
            pair=q.mix_budget_pair(lead,bg,band)
            for k,floor in [('fixed',1.),('bounded',.95)]:
                y,d=q.mix_budget(lead,bg,band,min_lead=floor);z,e=pair[k];np.testing.assert_array_equal(y,z);self.assertEqual(d,e)
    def test_missing_band_refusal(self):
        x=w.tone(500,.3).astype('f4');y,d=q.mix_budget(x,x,(475,525));self.assertIsNone(y);self.assertEqual(d['reason'],'MISSING_BAND_ENERGY')
    def test_invalid_budget(self):
        x=w.tone(500,.1).astype('f4')
        for kw in ({'min_lead':.8},{'min_lead':True},{'min_overlap':.6},{'ceiling':float('nan')},{'min_retention':1.1}):
            with self.assertRaises(ValueError):q.mix_budget(x,x,(475,525),**kw)
        with self.assertRaises(ValueError):q.split_band(x,600,400)
    def test_near_holdout(self):
        a,b,c=[self.by[f'near-gap-{i}'] for i in range(3)];self.assertIsNotNone(a['selected']);self.assertLess(a['gap_rmse'],1e-7);self.assertIsNotNone(b['prior']);self.assertIsNone(b['selected']);self.assertTrue(b['no_change']);self.assertEqual(a['observed'],c['observed']);self.assertEqual(a['output'],c['output']);self.assertGreater(c['gap_rmse'],.05)
    def test_fade_quality(self):
        for i in range(3):
            c=self.by[f'fade-{i}'];d=c['decision'];self.assertEqual(d['selected'],'120');m={r['route']:r['metrics'] for r in c['rows']};self.assertLess(m['120']['outside_error'],m['480']['outside_error']);self.assertEqual(m['120']['cut_db'],m['480']['cut_db']);self.assertEqual(m['120']['exterior_error'],0);self.assertLessEqual(m['120']['edge_delta'],.035)
        self.assertTrue(self.by['fade-3']['no_change'])
    def test_experience_lookup(self):
        for k,n in [('budget',5),('near-gap',3),('fade',4)]:self.assertEqual(len(ix.query(k)['measurements']),n)
    def test_tamper(self):
        r=copy.deepcopy(self.r);r['catalog_sha256']='bad'
        with self.assertRaises(ValueError):ix.build(r)
        r=copy.deepcopy(self.r);r['cases'][5]['selected']='bad'
        with self.assertRaises(AssertionError):ix.build(r)
        r=copy.deepcopy(self.r);r['cases'][0]['variants']['bounded']['budget']['gains'][0]=.1
        with self.assertRaises(AssertionError):ix.build(r)
if __name__=='__main__':unittest.main()
