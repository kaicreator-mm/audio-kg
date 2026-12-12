import copy
import hashlib
from graphlib import TopologicalSorter
import json
import unittest
from experience_index import build, read_baseline, current_nodes, compare, advice, feedback_preview, make_performance, sha, ROOT

class ExperienceIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b=read_baseline(); cls.nodes=cls.b['nodes']; cls.live=current_nodes()
    def query(self, unit, candidate, facts=None, nodes=None):
        return advice(self.b,self.nodes if nodes is None else nodes,unit,{} if facts is None else facts,candidate)['results'][0]
    def test_exact_rebuild_or_later_delta(self):
        if all(sha(ROOT / p)==d for p,d in self.b['source_pins'].items()):
            self.assertEqual(build(),self.b)
        else:
            delta=compare(self.b,self.live)
            self.assertFalse(delta['execution_authority'])
            self.assertEqual(set(delta['added']),set(self.live)-set(self.b['nodes']))
            self.assertEqual(set(delta['removed']),set(self.b['nodes'])-set(self.live))
    def test_performance_scope(self):
        self.assertEqual(len(self.b['performance']),10)
        for r in self.b['performance']:
            self.assertAlmostEqual(r['speedup'],r['baseline_seconds']/r['optimized_seconds'])
            self.assertFalse(r['execution_authority']);self.assertIn('NOT_FRESH_REPLAY',r['measurement'])
        if all(sha(ROOT / p)==d for p,d in self.b['source_pins'].items()):
            self.assertEqual(make_performance(self.b['nodes']),self.b['performance'])
    def test_legacy_ids_not_reassigned(self):
        for r in self.b['rules']:
            self.assertTrue(r['id'].startswith('EXR'));self.assertIn('EXP42',r['inherited_exp_refs'])
            self.assertTrue(all(x.startswith('EXP') for x in r['inherited_exp_refs']))

    def test_workline_dag_is_local(self):
        x=json.loads((ROOT/'experience/TASKS.json').read_text());d={n['id']:n['deps'] for n in x['nodes']}
        self.assertEqual(len(d),9);self.assertEqual(sum(map(len,d.values())),15)
        self.assertEqual(set(TopologicalSorter(d).static_order()),set(d));self.assertFalse(x['execution_authority']);self.assertFalse(x['global_algorithm_gate'])
    def test_exact_local_base_pins(self):
        pins=json.loads((ROOT/'experience/BASE-PINS.json').read_text())
        self.assertEqual(len(pins['files']),194)
        self.assertEqual(pins['baseline_head'],self.b['baseline_head'])
        if all(sha(ROOT / p)==d for p,d in self.b['source_pins'].items()):
            prefix='pipelines/music-analysis/music_algorithms/r44_candidates/'
            for p,d in pins['files'].items():
                if p.startswith(prefix):
                    data=(ROOT/p.removeprefix(prefix)).read_bytes()
                    self.assertEqual(hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest(),d)
    def test_all_168_have_rules_and_evidence(self):
        self.assertEqual(set(self.b['nodes']),{i for r in self.b['rules'] for i in r['subjects']})
        self.assertEqual(len(self.b['unit_groups']),41)
        self.assertEqual(sum(map(len,self.b['unit_groups'].values())),168)
        self.assertEqual(len(self.b['rules']),34)
        self.assertEqual(self.b['stats']['distinct_evidence_files'],35)
    def test_peers_not_interchangeable(self):
        self.assertEqual(self.b['peer_relation'],'SHARED_UNIT_REVIEW_NOT_EQUIVALENT_OR_INTERCHANGEABLE')
        self.assertIn('p03.fixed_ola_stretch',self.b['unit_groups']['vocal.timing.edit'])
        self.assertEqual(self.b['ast_review_leads'],[])
    def test_historical_pins(self):
        self.assertEqual(len(self.b['history']),9)
        for h in self.b['history']:
            self.assertRegex(h['git_blob'],r'^[0-9a-f]{40}$'); self.assertEqual(h['head'],self.b['baseline_head'])
        self.assertEqual(self.b['canonical_history']['git_blob'],self.b['history'][1]['git_blob'])
    def test_patterns_witness_types(self):
        self.assertEqual(len(self.b['patterns']),10)
        self.assertEqual(sum(p['witness']['scope']=='TEST_FIXTURE_ONLY' for p in self.b['patterns']),1)
        for p in self.b['patterns']:
            self.assertEqual(len(p['ordered_candidates']),2);self.assertFalse(p['execution_authority'])
    def test_reference_contamination(self):
        r=self.query('audio.denoise','p05.stereo_covariance_denoise',{'reference_target_free':False,'reference_compatible':True})
        self.assertEqual(r['status'],'CONTEXT_CONTRADICTED');self.assertIn('reference_target_free',r['contradicted_facts'])
    def test_missing_reference_is_not_failure(self):
        r=self.query('audio.denoise','p05.stereo_covariance_denoise')
        self.assertEqual(r['status'],'CONTEXT_MISSING');self.assertEqual(set(r['unknown_facts']),{'reference_target_free','reference_compatible'})
    def test_context_complete_not_authority(self):
        r=self.query('audio.denoise','p05.stereo_covariance_denoise',{'reference_target_free':True,'reference_compatible':True})
        self.assertEqual(r['status'],'CURATED_CONTEXT_NOT_QUALIFICATION');self.assertFalse(r['execution_authority']);self.assertEqual(r['quality'],'NOT_ASSESSED')
    def test_fft_latency_comparison(self):
        r=self.query('audio.denoise','p05.fft_noise_reduce',{'alignment_measured':True,'tail_accounted':True,'whole_span_checked':True,'matched_comparator':True})
        self.assertEqual(r['status'],'COMPARISON_ONLY_TESTED_SETTINGS');self.assertIn('EXR01',r['rules']);self.assertIn('EXR17',r['rules'])
    def test_ola_never_recommended(self):
        self.assertEqual(self.query('vocal.timing.edit','p03.fixed_ola_stretch')['status'],'NEGATIVE_BASELINE')
    def test_detector_context(self):
        r=self.query('audio.defect.detect','p05.hampel_evidence',{'independent_event_evidence':False})
        self.assertIn('independent_event_evidence',r['contradicted_facts']);self.assertFalse(r['execution_authority'])
    def test_stereo_context(self):
        r=self.query('audio.stereo.crossfeed','p04.delayed_stereo_crossfeed',{'intent_verified':True,'mono_checked':False,'matched_comparator':True})
        self.assertEqual(r['status'],'CONTEXT_CONTRADICTED');self.assertEqual(r['contradicted_facts'],['mono_checked'])
    def test_invalid_fact_and_unit(self):
        for facts in ({'reference_target_free':1},{'invented':True},[],'true'):
            with self.assertRaises(ValueError):self.query('audio.denoise','p05.stereo_covariance_denoise',facts)
        with self.assertRaises(ValueError):self.query('bad','p05.stereo_covariance_denoise')
        with self.assertRaises(ValueError):self.query('audio.denoise','p03.fixed_ola_stretch')
    def test_no_change_delta(self):
        r=compare(self.b,self.nodes);self.assertEqual((r['added'],r['removed'],r['changed']),([],[],[]));self.assertFalse(r['consolidation_due'])
    def test_increment_without_false_change(self):
        n=copy.deepcopy(self.nodes);n['new.route']={**n['p05.stereo_covariance_denoise'],'id':'new.route'}
        r=compare(self.b,n);self.assertEqual(r['added'],['new.route']);self.assertFalse(r['consolidation_due'])
        q=advice(self.b,n,'audio.denoise',{});self.assertEqual(q['added_since_baseline_in_unit'],['new.route']);self.assertNotIn('new.route',[x['id'] for x in q['results']])
    def test_threshold_delta(self):
        n=copy.deepcopy(self.nodes)
        for i in range(100):n[f'new.{i}']={**n['p05.stereo_covariance_denoise'],'id':f'new.{i}'}
        self.assertTrue(compare(self.b,n)['consolidation_due'])
    def test_changed_and_removed_are_stale(self):
        n=copy.deepcopy(self.nodes);n['p05.stereo_covariance_denoise']['limitations']='changed';del n['p05.reference_wiener']
        r=compare(self.b,n);self.assertEqual(r['changed'],['p05.stereo_covariance_denoise']);self.assertEqual(r['removed'],['p05.reference_wiener']);self.assertTrue(r['consolidation_due'])
        for i in ('p05.stereo_covariance_denoise','p05.reference_wiener'):
            self.assertEqual(self.query('audio.denoise',i,nodes=n)['status'],'STALE_BASELINE_REVIEW_REQUIRED')
    def event(self):
        return {'candidate':'p05.stereo_covariance_denoise','source_sha256':self.b['nodes']['p05.stereo_covariance_denoise']['source']['sha256'],'evidence_locator':'fixture://unverified','run_id':'fixture-001','observation':'synthetic metadata exercise','negative_result':'reference not verified','scope':'SYNTHETIC'}
    def test_feedback_pending_and_idempotent(self):
        e=self.event();r=feedback_preview(self.b,[e,e]);self.assertEqual(r['duplicates'],1);self.assertEqual(r['persistent_writes'],0);self.assertEqual(r['proposals'][0]['status'],'PENDING_REVIEW_NOT_INGESTED');self.assertFalse(r['execution_authority'])
    def test_feedback_conflict_and_bad_pin(self):
        e=self.event()
        with self.assertRaises(ValueError):feedback_preview(self.b,[e,{**e,'observation':'different'}])
        with self.assertRaises(ValueError):feedback_preview(self.b,[{**e,'source_sha256':'0'*64}])
        with self.assertRaises(ValueError):feedback_preview(self.b,[{**e,'scope':'ACCEPTED_PRODUCTION'}])
        with self.assertRaises(ValueError):feedback_preview(self.b,[{**e,'execution_authority':True}])
    def test_feedback_batch_bound(self):
        with self.assertRaises(ValueError):feedback_preview(self.b,[self.event()]*101)
    def test_all_advice_non_authorizing(self):
        for unit in self.b['unit_groups']:
            result=advice(self.b,self.nodes,unit,{})
            self.assertFalse(result['execution_authority']);self.assertEqual(result['ordering'],'lexical_not_quality_rank')
            for r in result['results']:self.assertFalse(r['execution_authority']);self.assertEqual(r['quality'],'NOT_ASSESSED')

if __name__=='__main__':unittest.main()
