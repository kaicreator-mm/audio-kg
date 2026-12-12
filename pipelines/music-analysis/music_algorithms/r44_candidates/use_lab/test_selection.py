import copy,json,unittest
from pathlib import Path
import numpy as np
import selection as s
import selection_index as ix
import workflows as w
HERE=Path(__file__).resolve().parent

class SelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=s.run();cls.cases=cls.r['cases'];cls.by={c['case']:c for c in cls.cases}
    def test_exact_replay(self):self.assertEqual(self.r,json.loads((HERE/'SELECTION-RESULTS.json').read_text()))
    def test_inventory_scope(self):
        self.assertEqual(len(self.cases),13);self.assertEqual(len(self.r['calls']),93);self.assertEqual(len(self.r['unique_algorithms']),10)
        self.assertFalse(self.r['execution_authority']);self.assertEqual(self.r['quality'],'NOT_ASSESSED')
    def test_decision_recompute(self):
        for c in self.cases:
            d=c['decision'];self.assertEqual(d,s.choose(c.get('rendered_routes',c['routes']),d['constraints'],d['objective']))
    def test_repair_heldout(self):
        for i in range(3):
            c=self.by[f'repair-select-{i}'];self.assertLess(c['after_rmse'],1e-7);self.assertGreater(c['hidden_event_rmse'],.01)
            self.assertEqual(len(c['rendered_routes']),1)
            self.assertEqual(c['decision']['selected'],c['validation_decision']['selected'])
    def test_repair_no_model(self):
        c=self.by['repair-select-3'];self.assertIsNone(c['decision']['selected']);self.assertTrue(c['no_change']);self.assertEqual(c['rendered_routes'],[])
    def test_gap_applicability(self):
        for i in (1,2,3):self.assertNotIn('pchip',[r['route'] for r in self.by[f'repair-select-{i}']['routes']])
    def test_local_protection(self):
        for i in range(4):
            c=self.by[f'vocal-select-{i}'];self.assertTrue(c['decision']['selected'].startswith('local-'))
            m=next(r['metrics'] for r in c['routes'] if r['route']==c['decision']['selected'])
            self.assertEqual(m['protected_rmse'],0);self.assertGreater(m['burst_cut_db'],10);self.assertLess(m['voiced_level_delta_db'],.04)
            self.assertTrue(all(e['outside_exact'] and e['edge_delta']==0 for e in c['local_edits']))
    def test_impossible_vocal(self):
        c=self.by['vocal-select-4'];self.assertIsNone(c['decision']['selected']);self.assertTrue(c['no_change'])
    def test_mix_retention(self):
        for i in range(3):
            c=self.by[f'mix-select-{i}'];self.assertEqual(c['decision']['selected'],'carved-global')
            m=next(r['metrics'] for r in c['routes'] if r['route']==c['decision']['selected']);self.assertLessEqual(m['final_grid16'],.4);self.assertGreater(m['nonoverlap_retention'],.3);self.assertLess(m['nonoverlap_retention'],.5)
    def test_mix_infeasible_no_artifact(self):
        c=self.by['mix-select-3'];self.assertIsNone(c['decision']['selected']);self.assertIsNone(c['output'])
    def test_missing_nan_bool_refused(self):
        r=[s.row('missing',True),s.row('nan',True,x=float('nan')),s.row('bool',True,x=True),s.row('incomplete',False,x=0.)];d=s.choose(r,{'x':(0,1)},'x');self.assertIsNone(d['selected']);self.assertTrue(all(x['reasons'] for x in d['decisions']))
    def test_infinite_and_boundaries(self):
        r=[s.row('inf',True,x=float('inf')),s.row('low',True,x=0.),s.row('high',True,x=1.)];self.assertEqual(s.choose(r,{'x':(0,1)},'x')['selected'],'low')
    def test_objective_unknown(self):self.assertIsNone(s.choose([s.row('a',True,x=1.)],{'x':(0,1)},'missing')['selected'])
    def test_invalid_contracts(self):
        for lim in ({},{'x':(1,0)},{'x':(None,None)},{'x':(True,1)},{'x':(float('inf'),1)}):
            with self.assertRaises(ValueError):s.choose([],lim,'x')
        with self.assertRaises(ValueError):s.choose([s.row('a',True,x=1),s.row('a',True,x=0)],{'x':(0,1)},'x')
    def test_tie(self):self.assertEqual(s.choose([s.row('b',True,x=1),s.row('a',True,x=1)],{'x':(0,1)},'x')['selected'],'a')
    def test_blend_bounds_and_geometry(self):
        x=np.zeros(w.N,'f4');y=np.full(w.N,.2,'f4');z=s.local_blend(x,y,100,500,48)
        np.testing.assert_array_equal(z[:101],x[:101]);np.testing.assert_array_equal(z[499:],x[499:]);self.assertEqual(z[200],y[200]);self.assertLessEqual(w.peak(z),w.peak(y))
        for args in ((-1,500,48),(100,500,201),(100,500,1),(True,500,48),(100,500,48.)):
            with self.assertRaises(ValueError):s.local_blend(x,y,*args)
    def test_lazy_eager_exact(self):
        a,b=w.Lab(),w.Lab()
        for i in range(4):
            l=s.repair(a,i);e=s.repair(b,i,lazy=False);self.assertEqual(l['output'],e['output']);self.assertEqual(l['decision']['selected'],e['decision']['selected'])
        self.assertLess(len(a.rows),len(b.rows))
    def test_stages_pinned(self):
        self.assertEqual([r['stage'] for r in self.r['calls']],list(range(93)))
        for r in self.r['calls']:
            if r['state']=='ABSTAIN':self.assertEqual(r['input'],r['output'])
            self.assertFalse(r['execution_authority'])
    def test_experience_consumption(self):
        for name,n,m in [('repair',3,1),('vocal',4,1),('mix',3,1)]:
            r=ix.query(name);self.assertEqual(r['selected'],n);self.assertEqual(r['no_feasible'],m);self.assertFalse(r['execution_authority'])
    def test_experience_tamper(self):
        r=copy.deepcopy(self.r);r['cases'][0]['decision']['selected']='fake'
        with self.assertRaises(ValueError):ix.build(r)
        r=copy.deepcopy(self.r);r['catalog_sha256']='wrong'
        with self.assertRaises(ValueError):ix.build(r)
if __name__=='__main__':unittest.main()
