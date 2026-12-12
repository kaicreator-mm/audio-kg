import copy,json,unittest
import numpy as np
from collections import Counter
from pathlib import Path
import workflows as w
import workflow_index as ix
HERE=Path(__file__).resolve().parent

class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r,cls.t=w.run();cls.stored=json.loads((HERE/'RESULTS.json').read_text());cls.cases=cls.r['cases'];cls.rows=cls.r['calls'];cls.p=json.loads((HERE/'PERFORMANCE.json').read_text())
    def test_exact_replay(self):self.assertEqual(self.r,self.stored)
    def test_inventory(self):
        self.assertEqual(len(self.cases),9);self.assertEqual(len(self.rows),92);self.assertEqual(len(self.r['unique_algorithms']),13)
        self.assertEqual(Counter(r['state'] for r in self.rows),{'RENDERED':83,'ABSTAIN':9})
    def test_scope(self):
        self.assertFalse(self.r['execution_authority']);self.assertEqual(self.r['quality'],'NOT_ASSESSED');self.assertTrue(all(r['execution_authority'] is False for r in self.rows))
    def test_receipt_pins(self):
        related=w.load_related();self.assertEqual([r['stage'] for r in self.rows],list(range(92)))
        for r in self.rows:
            self.assertEqual(r['source'],related[r['candidate']]['source']);self.assertEqual(r['catalog_entry_sha256'],related[r['candidate']]['catalog_entry_sha256']);self.assertEqual(r['input']['shape'],[w.N]);self.assertEqual(r['output']['shape'],[w.N]);self.assertLessEqual(r['peak'],1)
    def test_refusal(self):
        for r in self.rows:
            if r['state']=='ABSTAIN':self.assertEqual(r['input'],r['output'])
        groups=Counter((r['case'],r['branch']) for r in self.rows if r['state']=='ABSTAIN')
        self.assertEqual(len(groups),9)
        for key in groups:self.assertEqual(sum((r['case'],r['branch'])==key for r in self.rows),1)
    def test_repair_benefit(self):
        for c in self.cases[:3]:
            for key in ('inverse-am','inverse-pencil'):
                d=c['routes'][key];self.assertLess(d['whole_rmse'],c['inverse_only_rmse']*.001);self.assertLess(d['final_matched_rmse'],1e-6);self.assertTrue(d['intermediate_exterior_exact']);self.assertGreater(d['final_exterior_vs_original_rmse'],.001)
    def test_repair_order(self):
        for c in self.cases[:3]:self.assertGreater(c['routes']['gap-before-inverse']['whole_rmse'],c['routes']['inverse-am']['whole_rmse']*10)
    def test_pchip_bound(self):
        self.assertIn('inverse-pchip',self.cases[0]['routes'])
        for c in self.cases[1:3]:self.assertEqual(c['pchip_applicability'],'NOT_APPLICABLE_MAX32');self.assertNotIn('inverse-pchip',c['routes'])
    def test_hidden_content(self):
        for c in self.cases[:3]:self.assertGreater(c['negative']['hidden_event_local_rmse'],.04);self.assertFalse(c['negative']['wrong_frequency_completed'])
    def test_vocal_target(self):
        for c in self.cases[3:6]:self.assertTrue(c['pitch_unvoiced_exact']);self.assertLess(c['interior_after_rmse'],1e-6);self.assertGreater(c['interior_before_rmse'],.1)
    def test_vocal_order(self):
        for c in self.cases[3:6]:
            a,b,d=(c['routes'][x] for x in ('deess-compress','compress-deess','compress-only'));self.assertLess(a['burst_rms'],b['burst_rms']);self.assertLess(b['burst_rms'],d['burst_rms']);self.assertLess(abs(a['voiced_rms']-b['voiced_rms']),1e-5)
    def test_vocal_mismatch(self):
        for c in self.cases[3:6]:self.assertTrue(c['negative']['off_model_stopped']);self.assertTrue(c['negative']['preserved_stage_input'])
    def test_mix_master(self):
        for c in self.cases[6:]:
            for d in c['routes'].values():self.assertLessEqual(d['final_grid16'],.4);self.assertLessEqual(d['mix_sample_peak'],.450001);self.assertFalse(d['over_final_grid_target'])
            for k in ('local','global'):
                a,b=(c['routes'][p+'-'+k] for p in ('budget-only','carve-budget'));self.assertGreater(b['nonoverlap_amplitude'],a['nonoverlap_amplitude']);self.assertLess(b['nonoverlap_amplitude'],.2);self.assertLess(b['overlap_amplitude'],a['overlap_amplitude'])
    def test_final_stage(self):
        for c in self.cases[6:]:
            for label,d in c['routes'].items():
                rows=[r for r in self.rows if r['case']==c['case'] and r['branch']==label];self.assertEqual(rows[-1]['candidate'],'p04.tpdf_dither');self.assertEqual(rows[-1]['output'],d['final_pcm']);self.assertEqual(rows[-1]['input'],rows[-2]['output'])
    def test_invalid_pcm(self):
        for x in (np.zeros(w.N,'f8'),np.zeros(100,'f4'),np.full(w.N,np.nan,'f4'),np.full(w.N,1.1,'f4')):
            with self.assertRaises(ValueError):w.validate_pcm(x)
    def test_benchmark(self):
        self.assertEqual(self.p['max_delta'],0);self.assertEqual(self.p['shared_prefix_calls'],2);self.assertEqual(self.p['repeated_prefix_calls'],4);self.assertEqual(self.p['trials'],7);self.assertTrue(all(x<=.4 for x in self.p['final_grid16']));self.assertEqual(self.p['workflows_sha256'],w.sha((HERE/'workflows.py').read_bytes()))
    def test_index_query(self):
        for name in ix.SPECS:
            q=ix.query(name);self.assertFalse(q['execution_authority']);self.assertEqual(len(q['measured_cases']),3);self.assertTrue(q['negative'])
    def test_index_rejects_stale_scope_and_pins(self):
        for k,v in [('execution_authority',True),('recipe_sha256','0'*64),('base_head','0'*40)]:
            r=copy.deepcopy(self.r);r[k]=v
            with self.assertRaises(ValueError):ix.build(r)
        r=copy.deepcopy(self.r);r['calls'][0]['catalog_entry_sha256']='0'*64
        with self.assertRaises(ValueError):ix.build(r)

if __name__=='__main__':unittest.main()
