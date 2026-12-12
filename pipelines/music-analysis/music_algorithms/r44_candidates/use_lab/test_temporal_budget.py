import unittest,json,copy
import numpy as np
import temporal_budget as t
import temporal_index as ix
import workflows as w

class TemporalBudgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=t.run();cls.c=cls.r['cases']
    def test_exact_replay(self):self.assertEqual(self.r,json.loads((t.HERE/'TEMPORAL-RESULTS.json').read_text()))
    def test_basis(self):
        h=t.basis(48000,7);np.testing.assert_allclose(h.sum(axis=1),1,rtol=0,atol=2e-16);self.assertTrue(np.all(h>=0));self.assertEqual(h[0,0],1);self.assertEqual(h[-1,-1],1)
    def test_improvement(self):
        for c in self.c[:3]:
            a,b=[c['variants'][k]['measured'] for k in ('constant','temporal')];self.assertEqual(c['selected'],'temporal');self.assertGreater(b['retention'],1.5*a['retention']);self.assertEqual(a['lead_gain'],b['lead_gain']);self.assertGreater(b['modulation_residual_ratio'],.15);self.assertEqual(c['strict_modulation_selected'],'constant')
    def test_peak_after_dither(self):
        for c in self.c[:4]:
            for v in c['variants'].values():self.assertLessEqual(v['measured']['grid16'],.4);self.assertGreaterEqual(v['measured']['lead_gain'],.95);self.assertLess(v['measured']['quantization_rmse'],2e-5)
    def test_steady(self):
        c=self.c[3];self.assertEqual(c['selected'],'constant');self.assertEqual(c['variants']['constant']['measured']['output'],c['variants']['temporal']['measured']['output'])
    def test_negative(self):
        for c in self.c[4:]:self.assertIsNone(c['selected']);self.assertIsNone(c['output']);self.assertTrue(all(v['measured'] is None for v in c['variants'].values()))
    def test_invalid(self):
        x,b,band=t.fixture(1)
        for kw in ({'min_lead':True},{'min_retention':1.2},{'max_step':-1},{'ceiling':float('nan')}):
            with self.assertRaises(ValueError):t.render(x,b,band,**kw)
        with self.assertRaises(ValueError):t.prepare(x,b,band,k=10)
        with self.assertRaises(ValueError):t.prepare(x.astype(float),b,band)
    def test_reconstruction_and_slew(self):
        x,b,band=t.fixture(0);y,d=t.render(x,b,band);a,bg=t.q.split_band(b,*band);h=t.basis(len(x),7);g=h@d['overlap_knots'];r=h@d['residual_knots'];np.testing.assert_array_equal(y,(x.astype(float)*d['lead_gain']+a*g+bg*r).astype('f4'))
        for k in ('overlap_knots','residual_knots'):self.assertLessEqual(max(abs(np.diff(d[k]))),.25+1e-8)
    def test_zero_slew(self):
        x,b,band=t.fixture(1);y,d=t.render(x,b,band,max_step=0);z,e=t.q.mix_budget(x,b,band,min_lead=.95);np.testing.assert_allclose(y,z,rtol=0,atol=1e-7)
    def test_same_prep(self):
        x,b,band=t.fixture(1);a=w.fp(x);g=w.fp(b);p=t.prepare(x,b,band);hashes=[w.fp(v) for v in p]
        for step in (.1,.25):
            y,d=t.solve(x,band,p,max_step=step);z,e=t.render(x,b,band,max_step=step);np.testing.assert_array_equal(y,z);self.assertEqual(d,e)
        self.assertEqual(hashes,[w.fp(v) for v in p]);self.assertEqual(a,w.fp(x));self.assertEqual(g,w.fp(b))
    def test_experience(self):
        self.assertEqual(len(ix.query('temporal-budget')['measurements']),6);self.assertTrue(ix.query('shared-preparation')['measurements']['exact_output_and_receipts'])
    def test_tamper(self):
        r=copy.deepcopy(self.r);r['cases'][0]['selected']='constant'
        with self.assertRaises(AssertionError):ix.build(r)
        r=copy.deepcopy(self.r);r['calls'][0]['output']['sha256']='bad'
        with self.assertRaises(AssertionError):ix.build(r)
        r=copy.deepcopy(self.r);r['source_sha256']='bad'
        with self.assertRaises(ValueError):ix.build(r)
if __name__=='__main__':unittest.main()
