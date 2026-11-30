"""W8 candidate catalog, no executable measurement or approval."""
import json,unittest,collections
import catalog as c
import batch_mappings as bm
BASE=('K01','K02','K03','K04','K05','K10','K11','K12','K15')
OWNERS=BASE+('K08','K09')
class W8(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior=c.build(additional_owners=BASE)
        cls.d=c.build(additional_owners=OWNERS)
        cls.pilot=json.loads((c.ROOT/'pipelines/music-analysis/knowledge-consumption-overlay.json').read_text())['claims']
    def test_coverage(self):
        d=self.d
        self.assertEqual(c.digest(self.prior),'000750b8577ac0408828823372848e2d0d21eff9dbd9b7f8922e3c0d1ab53ed8')
        self.assertTrue(all(d['claims'][i]==r for i,r in self.prior['claims'].items()))
        self.assertEqual(len(d['claims']),754)
        self.assertEqual(len(set(d['claims'])|set(self.pilot)),757)
        self.assertEqual(d['external_required_mappings'],{})
        self.assertEqual(collections.Counter(i[:3] for i,r in d['claims'].items() if r['mapping']['mapping_origin']=='W8_PROPOSED'),{'K08':52,'K09':43})
        self.assertEqual(sum(len(r['case_view_refs']) for r in d['claims'].values()),3076)
        for i in self.prior['external_required_mappings']:
            if self.prior['external_required_mappings'][i]=='UNMIGRATED_REQUIRED':
                self.assertEqual(d['claims'][i]['mapping']['mapping_origin'],'W8_PROPOSED')
                self.assertEqual(d['required_closure'][i]['mapping'],d['claims'][i]['mapping'])
    def probe(self,i,n,req,exc=()):
        r=c.describe(self.d,i,n)['selected_target']
        states={x['kind']:x['selected_state'] for x in r['conditions']}
        self.assertTrue(all(states.get(k)=='REQUIRED_UNKNOWN' for k in req),(i,n,req,states))
        self.assertTrue(all(states.get(k)=='NOT_REQUIRED_FOR_SELECTED_TARGET' for k in exc),(i,n,exc,states))
        self.assertFalse(r['dispatch_authorized']);self.assertFalse(r['rights_authorized']);self.assertEqual(r['acceptedClaims'],0)
        self.assertTrue(all(x['state']=='UNKNOWN' for x in r['conditions']))
    def test_priority_boundaries(self):
        for i,n,req,exc in [
          ('K08-CL-DA03@1','rate_difference',('same_observation_duration','positive_reference_rate','actual_frame_count_difference','no_unaccounted_frame_loss','common_clock_reference'),('independent_sample_clock_measurement',)),
          ('K08-CL-DA06@1','resample',('duration_preserving_conversion','declared_rounding_boundary_policy','target_bandwidth_filter_scope'),('unchanged_samples',)),
          ('K08-CL-DA06@1','reinterpret',('unchanged_frame_count','unchanged_samples','rate_ratio_duration_frequency_relation'),('duration_preserving_conversion',)),
          ('K08-CL-DA25@1','actual_latency',('independent_calibrated_end_to_end_measurement','exact_path_configuration'),('frame_count',)),
          ('K08-CL-DA26@1','per_callback',('actual_callback_frame_count','positive_applicable_sample_rate','same_callback_identity','common_clock','each_callback_completion_time','no_mean_substitution'),()),
          ('K09-CL-MP03@1','restore',('independent_restore_test','exact_backup_identity','actual_media_plugin_and_state_readback'),()),
          ('K09-CL-MP19@1','delivery',('per_artifact_editability_processing_loss_and_authority_scope','actual_recipient_delivery_requirements'),()),
          ('K09-CL-MP21@1','reopen',('independent_reopen_and_readback','actual_dependency_availability','exact_plugin_binary_version_and_state','current_license_scope_evidence','declared_bitwise_or_tolerance_comparison','actual_rerender_evidence'),('project_dependency_distribution_permission',)),
          ('K09-CL-MP21@1','degrade_intent',('confirmed_downgraded_delivery_agreement',),('project_dependency_distribution_permission',)),
          ('K09-CL-MP22@1','edit',('exact_object_version','original_material_hash','shared_dependency_graph','immutable_baseline_and_independent_candidate','rollback_conditions','scoped_project_revision_permission','current_exact_grant'),()),
          ('K09-CL-MP23@1','amplitude_vector',('common_sample_grid','uniform_linear_gain','no_clipping','samplewise_amplitude_comparison'),('attributed_listener_preference',)),
          ('K09-CL-MP23@1','blind_listening',('current_safe_listening_conditions','independent_blinded_protocol','actual_loudness_matched_stimuli','playback_environment_order_and_protocol','valid_response_denominator'),('samplewise_amplitude_comparison',))
        ]:self.probe(i,n,req,exc)
    def test_other_boundaries(self):
        for i,n,req,exc in [
          ('K08-CL-DA01@1','ideal',('strict_nyquist_bandlimit','uniform_positive_sample_rate'),('folded_frequency_equivalence',)),
          ('K08-CL-DA08@1','grid',('actual_window_length','fft_length','positive_sample_rate'),('nonzero_overlap_normalization',)),
          ('K08-CL-DA35@1','inverse',('complex_spectrum','nonzero_window_square_sum','hop'),('zero_window_square_sum',)),
          ('K08-CL-DA44@1','actual',('independent_event_clock_calibration','retained_residuals_and_model_check'),()),
          ('K08-CL-DA51@1','metric',('nonzero_reference','nonzero_scaling','nondegenerate_denominator'),('independent_reference_and_candidate_identity',)),
          ('K09-CL-MP05@1','absolute_lock',('absolute_time_reference','fixed_seconds'),('audio_time_transform',)),
          ('K09-CL-MP38@1','pan',('mono_input_identity','declared_pan_law'),('stereo_input_identity',)),
          ('K09-CL-MP38@1','balance',('stereo_input_identity','declared_balance_weights'),('mono_input_identity',)),
          ('K09-CL-MP41@1','encoded',('exact_encoded_version','independent_decoded_true_peak_measurement'),('independent_source_peak_measurement',)),
          ('K09-CL-MP48@1','actual',('independent_terminal_state_readback','actual_rollback_or_confirmation_evidence'),())
        ]:self.probe(i,n,req,exc)
    def test_frozen_and_review_only(self):
        for owner in ('K08','K09'):
            p=json.loads((c.ROOT/f'knowledge/{owner}/candidate.json').read_text())
            for r in p['records']:
                self.assertEqual(self.d['records'][c.ref(r)],r)
                if r['type']!='Claim':continue
                i=c.ref(r);m=self.d['claims'][i]['mapping']
                if i in self.pilot:
                    for k in ('scope','semantic','annotation'):self.assertEqual(m[k],self.pilot[i][k])
                    continue
                self.assertIsNone(m['symbolic_operation']);self.assertEqual(m['candidate_proxies'],[])
                for n in m['target_variants']:self.probe(i,n,tuple(m['target_variants'][n]['required_conditions']))
                for k,v in [('statement',r['statement']),('limits',r['limits']),('condition',self.d['records'][r['context']]['condition'])]:
                    self.assertEqual(c.restore(m['source_views'][k]),v)
    def test_retrieval(self):
        for lang in c.LANGS:
            for terms,pos,neg in [
                (['sampling','frequency'],'K08-CL-DA01@1','K09-CL-MP03@1'),
                (['mixing','data_flow'],'K09-CL-MP02@1','K08-CL-DA29@1'),
                (['latency','real_time'],'K08-CL-DA26@1','K09-CL-MP23@1')
            ]:
                q=c.query(self.d,terms,lang);self.assertIn(pos,q['matched_roots']);self.assertNotIn(neg,q['matched_roots']);self.assertFalse(q['dispatch_authorized']);self.assertEqual(q['acceptedClaims'],0)
    def test_deterministic(self):
        self.assertEqual(c.digest(self.d),c.digest(c.build(additional_owners=OWNERS)))
