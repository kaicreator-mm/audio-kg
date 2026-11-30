"""Cumulative W9/W10 candidate mapping only. No real-world evaluation or execution."""
import collections,json,unittest
import catalog as c
import target_contracts as tc
import batch_mappings as bm
BASE=('K01','K02','K03','K04','K05','K06','K07','K08','K09','K10','K11','K12','K15')
W9=BASE+('K14','K17')
FULL=W9+('K18','K19')
class W910(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior=c.build(additional_owners=BASE)
        cls.w9=c.build(additional_owners=W9)
        cls.d=c.build(additional_owners=FULL)
        cls.pilot=json.loads((c.ROOT/'pipelines/music-analysis/knowledge-consumption-overlay.json').read_text())['claims']
    def probe(self,i,n,req=(),exc=()):
        r=c.describe(self.d,i,n)['selected_target']
        states={x['kind']:x['selected_state'] for x in r['conditions']}
        self.assertTrue(all(states.get(k)=='REQUIRED_UNKNOWN' for k in req),(i,n,req,states))
        self.assertTrue(all(states.get(k)=='NOT_REQUIRED_FOR_SELECTED_TARGET' for k in exc),(i,n,exc,states))
        self.assertFalse(r['dispatch_authorized']);self.assertFalse(r['rights_authorized']);self.assertEqual(r['acceptedClaims'],0)
        self.assertTrue(all(x['state']=='UNKNOWN' for x in r['conditions']))
        return r
    def test_cumulative_coverage(self):
        self.assertEqual(c.digest(self.prior),'e4894d2e3e4ff0cda39455c9498bb4c4e271ec7bb851cbe07b610bb43554d149')
        self.assertEqual(len(self.w9['claims']),940);self.assertEqual(len(self.d['claims']),1024)
        for old,new in ((self.prior,self.w9),(self.w9,self.d)):
            self.assertTrue(all(new['claims'][i]==r for i,r in old['claims'].items()))
        self.assertEqual(len(self.pilot),44)
        self.assertEqual(self.d['external_required_mappings'],{})
        self.assertEqual(len(self.d['required_closure']),1024)
        self.assertEqual(len(self.d['required_edges']),477)
        self.assertEqual(sum(len(r['case_view_refs']) for r in self.d['claims'].values()),4156)
        self.assertEqual(collections.Counter(i[:3] for i,r in self.d['claims'].items() if r['mapping']['mapping_origin'] in ('W9_PROPOSED','W10_PROPOSED')),{'K14':48,'K17':29,'K18':44,'K19':40})
    def test_all_original_records_and_pilots(self):
        expected=set()
        for n in range(1,20):
            owner=f'K{n:02d}'
            p=json.loads((c.ROOT/f'knowledge/{owner}/candidate.json').read_text())
            for r in p['records']:
                i=c.ref(r);self.assertEqual(self.d['records'][i],r)
                if r['type']!='Claim':continue
                expected.add(i);m=self.d['claims'][i]['mapping']
                if i in self.pilot:
                    for k in ('scope','semantic','annotation'):self.assertEqual(m[k],self.pilot[i][k])
                elif owner in ('K14','K17','K18','K19'):
                    self.assertIsNone(m['symbolic_operation']);self.assertEqual(m['candidate_proxies'],[])
                    for k,v in [('statement',r['statement']),('limits',r['limits']),('condition',self.d['records'][r['context']]['condition'])]:
                        self.assertEqual(c.restore(m['source_views'][k]),v)
                    for n,v in m['target_variants'].items():self.probe(i,n,tuple(v['required_conditions']))
        self.assertEqual(expected,set(self.d['claims']))
    def test_education(self):
        for i,n,req,exc in [
          ('K14-CL-ED01@1','transfer',('exact_unseen_task','independent_transfer_evidence'),('independent_explanation_evidence','independent_task_result')),
          ('K14-CL-ED08@1','first_read',('verified_unseen_material','independent_first_read_result'),('familiar_material_exposure','actual_memory_performance')),
          ('K14-CL-ED15@1','retention',('exact_original_task','predeclared_delay','independent_delayed_result'),('independent_transfer_result','independent_immediate_result')),
          ('K14-CL-ED17@1','equivalence',('independent_construct_preservation_evidence','exact_supported_task_version'),('independent_construct_change_evidence',)),
          ('K14-CL-ED18@1','independent',('prompt_removed','actual_independent_result'),('actual_assisted_result',)),
          ('K14-CL-ED25@1','actual',('independent_per_construct_evidence','unmeasured_construct_status','exact_goal_version'),()),
          ('K14-CL-ED43@1','states',('distinct_absent_unmeasured_corrected_first_independent_states',),()),
          ('K14-CL-ED47@1','protocol',('same_anonymous_learner_identity','task_content_equivalence','exposure_history','difficulty_match'),())
        ]:self.probe(i,n,req,exc)
    def test_cognition(self):
        for i,n,req,exc in [
          ('K17-CL-MC02@1','phase',('single_phase_shift','restored_original_period'),('sustained_period_change',)),
          ('K17-CL-MC09@1','cued_recall',('learned_cue_target_association','cue_at_test','generated_response_scoring'),('old_new_label_rule','free_recall_no_item_specific_cue')),
          ('K17-CL-MC10@1','boundary',('extreme_hit_or_false_alarm_rate','declared_boundary_correction_or_undefined_status'),('interior_hit_false_alarm_rates',)),
          ('K17-CL-MC15@1','actual',('exact_training_test_corpus_versions','causal_prefix_only_input','independent_prediction_trace'),()),
          ('K17-CL-MC17@1','arousal',('attributed_arousal_rating','exact_stimulus_scale'),('independent_physiological_measurement','attributed_felt_emotion_rating','attributed_preference_rating')),
          ('K17-CL-MC19@1','fmri',('within_pleasurable_music_peak_anticipation_neutral_rating_windows','scan_termination'),('pleasurable_neutral_music_ligand_comparison',)),
          ('K17-CL-MC21@1','actual',('target_myanmar_language_listener_population','exact_matched_task_material','independent_response_evidence'),()),
          ('K17-CL-MC28@1','equivalence',('predeclared_equivalence_margin','applicable_interval_rule','confidence_interval_bounds'),('null_reference',)),
          ('K17-CL-MC30@1','proposal',('proposed_protocol_only','no_actual_participant_or_recording'),('human_participant_research_permission','research_recording_permission','human_imaging_research_permission'))
        ]:self.probe(i,n,req,exc)
    def test_synthesis(self):
        for i,n,req,exc in [
          ('K18-CL-SD04@1','model',('strictly_below_nyquist_positive_harmonics','positive_sample_rate'),('independent_alias_measurement',)),
          ('K18-CL-SD07@1','ring',('two_sinusoid_product',),('amplitude_modulation_with_dc_bias','frequency_or_phase_modulation')),
          ('K18-CL-SD14@1','trajectory',('grain_start_trajectory','independent_internal_read_rate'),('same_source_segment',)),
          ('K18-CL-SD15@1','bounds',('exact_source_frame_length','no_wrap_no_padding_policy','grain_duration_and_read_rate'),()),
          ('K18-CL-SD25@1','model',('current_envelope_value','note_off_time','release_target'),()),
          ('K18-CL-SD30@1','candidate',('exact_directed_graph','declared_delay_nodes','acyclic_remaining_graph'),('independent_offline_graph_and_stability_evidence',)),
          ('K18-CL-SD37@1','pitch',('current_receiver_bend_sensitivity','center_and_endpoint_convention'),('midi1_pitch_bend_two_seven_bit_bytes',)),
          ('K18-CL-SD41@1','zero',('zero_amplitude_sum',),('positive_amplitude_sum',))
        ]:self.probe(i,n,req,exc)
    def test_live_audio(self):
        for i,n,req,exc in [
          ('K19-CL-LS02@1','child',('current_child_targeted_event_policy','independent_applicable_peak_conditions'),('current_general_audience_policy','independent_personal_dose_evidence')),
          ('K19-CL-LS13@1','overall',('independent_coverage_evidence','independent_spectral_balance_evidence','independent_sti_evidence','independent_stability_evidence','independent_applicable_exposure_evidence'),()),
          ('K19-CL-LS18@1','pre',('pre_fader_tap','input_and_send_gain','no_other_changes'),('post_fader_tap','input_send_fader_gain')),
          ('K19-CL-LS24@1','unknown',('request_sent_without_confirmed_receipt','current_state_unknown'),('independent_authorized_device_state_readback',)),
          ('K19-CL-LS30@1','subscription',('exact_device_firmware_configuration','independent_effective_subscription_latency_readback'),('independent_late_interval_count','independent_calibrated_end_to_end_measurement')),
          ('K19-CL-LS30@1','late',('exact_subscription_monitor_scope_window_availability','independent_late_interval_count'),('independent_effective_subscription_latency_readback',)),
          ('K19-CL-LS34@1','child',('who_2022_f1_5_3_scope','child_targeted_more_conservative_policy_and_peak'),('who_2022_general_audience_scope',)),
          ('K19-CL-LS40@1','closure',('independent_coverage_sti_exposure_retest_evidence','qualified_site_acceptance'),())
        ]:self.probe(i,n,req,exc)
        stops={'stop_reference':'missing_audience_reference_position','stop_calibration':'missing_valid_calibration','stop_policy':'unknown_audience_age_or_applicable_policy','stop_peak_condition':'missing_applicable_peak_condition','stop_peak_result':'missing_peak_result','stop_worker':'missing_independent_occupational_exposure_evidence','stop_venue':'unknown_qualified_site_authority'}
        for n,k in stops.items():self.probe('K19-CL-LS33@1',n,(k,),tuple(v for v in stops.values() if v!=k))
        self.probe('K19-CL-LS33@1','review',('current_audience_population_age_and_event_type','current_applicable_audience_policy','independent_calibrated_audience_level_and_reference_position','independent_applicable_peak_condition','independent_peak_result','independent_occupational_exposure_evidence','current_qualified_site_authority'),tuple(stops.values()))
    def test_exact_authority(self):
        for wave,count in [('w9',4),('w10',6)]:
            uses=tc.authority_registry(bm.HERE/f'{wave}-authority.tsv');self.assertEqual(len(uses),count)
            for (i,n),u in uses.items():
                r=self.probe(i,n,tuple(tc.AUTH_SCOPE)+tuple(u['permissions']))
                self.assertEqual(r['requested_use'],n)
                self.assertEqual({x['kind'] for x in r['conditions'] if x['required'] and x['category']=='AUTHORITY'},set(u['permissions'])|set(u['shared_constraints']))
    def test_retrieval(self):
        for lang in c.LANGS:
            for terms,pos,neg in [
              (['music_education','learning_retention'],'K14-CL-ED15@1','K18-CL-SD25@1'),
              (['music_cognition','emotion'],'K17-CL-MC17@1','K19-CL-LS30@1'),
              (['synthesis','sampling'],'K18-CL-SD04@1','K14-CL-ED01@1'),
              (['live_audio','performance_safety'],'K19-CL-LS33@1','K17-CL-MC10@1')
            ]:
                q=c.query(self.d,terms,lang);self.assertIn(pos,q['matched_roots']);self.assertNotIn(neg,q['matched_roots']);self.assertEqual(q['acceptedClaims'],0);self.assertFalse(q['dispatch_authorized'])
