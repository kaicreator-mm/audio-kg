import copy
import json
import unittest
from itertools import combinations
from experience_index import current_nodes, HERE
from experience_successor import load, build, check_receipt, query, verify
from use_feedback import run

class SuccessorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b,cls.r,cls.s=load();cls.live=current_nodes()
    def test_reproducible_successor(self):
        self.assertEqual(build(self.b,self.r),self.s)
    def test_exact_actual_replay(self):
        r=verify();self.assertTrue(r['receipt_replayed_exact']);self.assertEqual(r['actual_calls'],12);self.assertEqual(r['unique_candidates'],9)
    def test_all_roles_and_pairs(self):
        s=self.s['semantic'];self.assertEqual(set(s['candidate_families']),set(self.b['nodes']))
        expected={p for ids in self.b['unit_groups'].values() for p in combinations(sorted(ids),2)}
        self.assertEqual(len(expected),660);self.assertEqual({tuple(p['pair']) for p in s['same_unit_pairs']},expected)
        self.assertEqual(len(s['same_unit_pairs']),660)
    def test_no_proof_or_removal_inferred(self):
        s=self.s['semantic'];self.assertEqual(s['stats']['automatic_removals'],0)
        self.assertTrue(all(not p['execution_authority'] and p['equivalence'] in {'UNPROVEN','DISTINCT_OUTPUT_WITNESS_NOT_GLOBAL_PROOF'} for p in s['same_unit_pairs']))
        self.assertEqual(sum('receipt_comparison' in p for p in s['same_unit_pairs']),4)
    def test_cross_unit_review_only(self):
        for p in self.s['semantic']['cross_unit_review_leads']:
            a,b=p['pair'];self.assertNotEqual(self.b['nodes'][a]['unit'],self.b['nodes'][b]['unit']);self.assertEqual(p['equivalence'],'UNPROVEN')
    def test_integer_not_fractional(self):
        r=self.r['comparisons'][2];self.assertTrue(r['integer_delay_exact_equal']);self.assertGreater(r['fractional_rmse_between_routes'],.01)
        self.assertLess(r['interior_rmse_to_analytic_shift'][0],r['interior_rmse_to_analytic_shift'][1])
    def test_stereo_support_difference(self):
        r=self.r['comparisons'][3];self.assertGreater(r['side_2800_amplitude'][1],1.9*r['side_2800_amplitude'][0])
    def test_composition_uses_transformed_reference(self):
        c=self.r['composition'];self.assertTrue(c['intermediate_outside_exact']);self.assertFalse(c['final_outside_equals_original']);self.assertTrue(c['final_outside_equals_transformed_target']);self.assertLess(c['output_rmse'],c['control_rmse'])
    def test_reference_negative_retained(self):
        r=self.r['rows'];self.assertEqual(r[5]['advice_status'],'CONTEXT_CONTRADICTED');self.assertGreater(r[5]['output_rmse'],r[4]['output_rmse'])
    def test_pre_call_unknown_not_fabricated(self):
        self.assertIn('final_peak_measured',self.r['rows'][0]['unknown_facts_before_call']);self.assertNotIn('final_peak_measured',self.r['rows'][0]['facts_before_call'])
    def test_no_execution_or_quality_promotion(self):
        self.assertFalse(self.s['execution_authority']);self.assertFalse(self.s['automatic_rule_replacement']);self.assertTrue(all(not x['execution_authority'] and x['quality']=='NOT_ASSESSED' for x in self.s['reviewed_local_supplements']))
    def test_actual_feedback_consumed(self):
        r=query(self.b,self.s,self.live,'audio.denoise',{'reference_target_free':False,'reference_compatible':False},'p05.cycle_spun_haar')['results'][0]
        self.assertEqual(r['status'],'CONTEXT_CONTRADICTED');self.assertEqual({x['id'] for x in r['local_feedback']},{'EXS02','EXS06'})
    def test_feedback_not_replacing_prior_rules(self):
        r=query(self.b,self.s,self.live,'audio.declick',{},'p05.pchip_gap')['results'][0]
        self.assertIn('EXR05',r['rules']);self.assertEqual({x['id'] for x in r['local_feedback']},{'EXS01','EXS05'})
    def test_stale_peer_withholds_shared_feedback(self):
        live=copy.deepcopy(self.live);live['p05.hermite_declick']['fingerprint']='changed'
        r=query(self.b,self.s,live,'audio.declick',{},'p05.pchip_gap')['results'][0]
        self.assertEqual({x['id'] for x in r['local_feedback']},{'EXS05'});self.assertEqual(r['stale_feedback_withheld'],1)
    def test_stale_source_blocks_replay(self):
        live=copy.deepcopy(self.live);live.pop('p05.pchip_gap')
        with self.assertRaisesRegex(ValueError,'stale recipe'):run(self.b,live)
    def test_receipt_wrong_source_rejected(self):
        r=copy.deepcopy(self.r);r['rows'][0]['source_sha256']='0'*64
        with self.assertRaises(ValueError):check_receipt(self.b,r)
    def test_receipt_real_scope_promotion_rejected(self):
        r=copy.deepcopy(self.r);r['scope']='REAL_USE_UNREVIEWED'
        with self.assertRaises(ValueError):check_receipt(self.b,r)
    def test_receipt_missing_candidate_rejected(self):
        r=copy.deepcopy(self.r);r['rows'].pop()
        with self.assertRaises(ValueError):check_receipt(self.b,r)
    def test_no_duplicate_supplement(self):
        x=self.s['reviewed_local_supplements'];self.assertEqual(len(x),6);self.assertEqual(len({v['id'] for v in x}),6);self.assertEqual(len({(tuple(v['predecessor_rules']),tuple(v['subjects']),v['receipt_pointer']) for v in x}),6)

if __name__=='__main__':unittest.main()
