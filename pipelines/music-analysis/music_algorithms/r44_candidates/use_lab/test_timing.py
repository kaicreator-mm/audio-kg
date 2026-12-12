import unittest,json
import numpy as np
import timing as t
import workflows as w

class TimingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.result=t.run()
    def test_exact_replay(self):self.assertEqual(self.result,json.loads((t.HERE/'TIMING-RESULTS.json').read_text()))
    def test_actual_invocations(self):
        self.assertEqual(len(self.result['calls']),36)
        self.assertEqual(sum(c['helper'] for c in self.result['calls']),16)
        self.assertTrue(all(c['stage']==i and c['execution_authority'] is False for i,c in enumerate(self.result['calls'])))
    def test_explicit_target(self):
        for c in self.result['cases'][:4]:
            self.assertEqual(c['uniform']['max_target_error_frames'],3600)
            self.assertTrue(c['adaptive']['core_exact'] and c['adaptive']['seam_neighbor_exact'])
            self.assertEqual(c['adaptive']['output']['shape'],[144000])
    def test_core_samples(self):
        x,s,d,n=t.fixture(0);old=x.copy();lab=t.Lab();p=t.prepare(lab,'test',x,s,d,n);y,r=t.compose(x,s,d,n,p)
        self.assertEqual(r['status'],'RENDERED')
        for a,b in zip(s,d):np.testing.assert_array_equal(x[a-t.H-1:a+t.H+2],y[b-t.H-1:b+t.H+2])
        np.testing.assert_array_equal(x,old)
    def test_adaptive_metric(self):
        def shape(c,k):return np.mean([g['options'][g['selected']]['shape'] for g in c[k]['gaps']])
        for c in self.result['cases'][:3]:
            self.assertLess(shape(c,'adaptive'),min(shape(c,'fixed-wsola'),shape(c,'fixed-pv')))
            routes={g['options'][g['selected']]['route'] for g in c['adaptive']['gaps']}
            self.assertEqual(routes,{t.WS,t.PV})
    def test_final_grid(self):
        for c in self.result['cases']:
            if c['adaptive']['status']!='ABSTAIN':self.assertLessEqual(c['adaptive']['grid16'],.95)
    def test_refusal_atomic(self):
        for i,reason in [(4,'GAP_SUPPORT'),(6,'UNMARKED_ABRUPT_EVENT')]:
            x,s,d,n=t.fixture(i);lab=t.Lab();p=t.prepare(lab,'test',x,s,d,n);y,r=t.compose(x,s,d,n,p)
            self.assertEqual(r['reason'],reason);self.assertEqual(lab.calls,[]);np.testing.assert_array_equal(y,x);self.assertFalse(np.shares_memory(x,y))
    def test_strict_no_feasible(self):
        for c in self.result['cases'][:3]:self.assertEqual(c['strict']['status'],'ABSTAIN');self.assertTrue(c['strict']['input_exact'])
    def test_silence_and_identity(self):
        c=self.result['cases'][3];self.assertEqual(c['adaptive']['status'],'RENDERED');self.assertEqual(c['adaptive']['gaps'][0]['options'][0]['shape'],0.)
        c=self.result['cases'][5];self.assertEqual(c['adaptive']['status'],'IDENTITY');self.assertTrue(c['adaptive']['input_exact']);self.assertFalse(any(q['case']==c['case'] for q in self.result['calls']))
    def test_shared_profile_parity(self):
        x,s,d,n=t.fixture(1);a=t.Lab();b=t.Lab();p=t.prepare(a,'x',x,s,d,n,False);q=t.prepare(b,'x',x,s,d,n,True)
        self.assertEqual(a.calls,b.calls)
        for k in (None,t.WS,t.PV):
            y,r=t.compose(x,s,d,n,p,k);z,v=t.compose(x,s,d,n,q,k);np.testing.assert_array_equal(y,z);self.assertEqual(r,v)
    def test_invalid_geometry(self):
        x,s,d,n=t.fixture(0)
        for bad in ([1,2,3],[38400,38400,111600],[True,68400,111600],[111600,68400,38400]):
            with self.assertRaises(ValueError):t.geometry(x,s,bad,n)
        with self.assertRaises(ValueError):t.geometry(x.astype(float),s,d,n)
        with self.assertRaises(ValueError):t.geometry(x,s,d,True)
    def test_initial_negative_preserved(self):
        c=json.loads((t.HERE/'TIMING-INITIAL.json').read_text())['cases'][6]
        self.assertEqual(c['adaptive']['status'],'RENDERED');self.assertEqual(c['adaptive']['unmarked_event']['offset_from_linear_map'],-236)
        self.assertEqual(self.result['cases'][6]['adaptive']['reason'],'UNMARKED_ABRUPT_EVENT')
    def test_invalid_constraints(self):
        x,s,d,n=t.fixture(4)
        with self.assertRaises(ValueError):t.compose(x,s,d,n,'GAP_SUPPORT',shape_cap=float('nan'))
        with self.assertRaises(ValueError):t.compose(x,s,d,n,'GAP_SUPPORT',shape_cap=True)
    def test_output_clock_change(self):
        x,s,_,n=t.fixture(0);d=[38000,73500,111000];n+=3600;lab=t.Lab();p=t.prepare(lab,'test',x,s,d,n);y,r=t.compose(x,s,d,n,p)
        self.assertEqual(r['status'],'RENDERED');self.assertEqual(len(y),n)
        for a,b in zip(s,d):np.testing.assert_array_equal(x[a-t.H:a+t.H+1],y[b-t.H:b+t.H+1])
if __name__=='__main__':unittest.main()
