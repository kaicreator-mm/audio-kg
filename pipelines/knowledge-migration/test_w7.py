"""W7 cumulative candidate mapping: source identity, target selection and review-only scope."""
import collections,json,unittest
import catalog as c
import target_contracts as tc
import batch_mappings as bm
BASE=('K01','K02','K03','K04','K05','K08','K09','K10','K11','K12','K15')
OWNERS=BASE+('K06','K07')
class W7(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior=c.build(additional_owners=BASE)
        cls.d=c.build(additional_owners=OWNERS)
        cls.pilot=json.loads((c.ROOT/'pipelines/music-analysis/knowledge-consumption-overlay.json').read_text())['claims']
    def probe(self,i,n,req=(),exc=()):
        r=c.describe(self.d,i,n)['selected_target']
        states={x['kind']:x['selected_state'] for x in r['conditions']}
        self.assertTrue(all(states.get(k)=='REQUIRED_UNKNOWN' for k in req),(i,n,req,states))
        self.assertTrue(all(states.get(k)=='NOT_REQUIRED_FOR_SELECTED_TARGET' for k in exc),(i,n,exc,states))
        self.assertFalse(r['dispatch_authorized']);self.assertFalse(r['rights_authorized']);self.assertEqual(r['acceptedClaims'],0)
        self.assertTrue(all(x['state']=='UNKNOWN' for x in r['conditions']))
        return r
    def test_coverage(self):
        d=self.d
        self.assertEqual(c.digest(self.prior),'28fa73ff43a370e2d9588779bc86965ac207ab492714911320af9da490776bc8')
        self.assertTrue(all(d['claims'][i]==r for i,r in self.prior['claims'].items()))
        self.assertEqual(len(d['claims']),862)
        self.assertEqual(len(set(d['claims'])|set(self.pilot)),863)
        self.assertEqual(d['external_required_mappings'],{})
        self.assertEqual(collections.Counter(i[:3] for i,r in d['claims'].items() if r['mapping']['mapping_origin']=='W7_PROPOSED'),{'K06':57,'K07':49})
        self.assertEqual(sum(len(r['case_view_refs']) for r in d['claims'].values()),3508)
    def test_source_identity_and_selected_obligations(self):
        for owner in ('K06','K07'):
            p=json.loads((c.ROOT/f'knowledge/{owner}/candidate.json').read_text())
            for r in p['records']:
                self.assertEqual(self.d['records'][c.ref(r)],r)
                if r['type']!='Claim':continue
                i=c.ref(r);m=self.d['claims'][i]['mapping']
                if i in self.pilot:
                    for k in ('scope','semantic','annotation'):self.assertEqual(m[k],self.pilot[i][k])
                    continue
                self.assertIsNone(m['symbolic_operation']);self.assertEqual(m['candidate_proxies'],[])
                for n,v in m['target_variants'].items():self.probe(i,n,tuple(v['required_conditions']))
                for k,v in [('statement',r['statement']),('limits',r['limits']),('condition',self.d['records'][r['context']]['condition'])]:
                    self.assertEqual(c.restore(m['source_views'][k]),v)
    def test_vocal_boundaries(self):
        self.probe('K06-CL-VT01@1','candidate',('explicit_learning_goal','current_teacher_confirmed_comfortable_range','current_learner_consent','current_risk_review'),('independent_longitudinal_voice_classification_evidence',))
        i='K06-CL-VT02@1';uses={'live':'live_teaching_permission','record':'teaching_recording_permission','upload':'teaching_upload_permission','reuse':'teaching_reuse_permission'}
        for n,p in uses.items():self.probe(i,n,(p,'current_exact_grant')+tuple(tc.AUTH_SCOPE),tuple(v for v in uses.values() if v!=p))
        self.probe('K06-CL-VT11@1','estimate_reference',('positive_reference_estimate_hz','valid_voiced_periodic_window','same_time_window','same_frequency_units','independent_reference_identity'),('positive_target_estimate_hz','positive_reference_target_hz'))
        self.probe('K06-CL-VT13@1','recognition',('target_language_qualified_listener_population','exact_candidate_version','unassisted_recognition_task','valid_response_denominator','actual_word_identification'))
        for n,goal,other in [('smooth','declared_smooth_goal','declared_contrast_goal'),('contrast','declared_contrast_goal','declared_smooth_goal')]:
            self.probe('K06-CL-VT16@1',n,(goal,'independent_listener_response','current_comfortable_range','current_learner_consent','current_risk_review'),(other,))
        for n,cond in [('assisted','actual_assisted_result'),('immediate','actual_immediate_independent_result'),('delayed','actual_delayed_independent_result'),('transfer','actual_independent_transfer_result')]:
            self.probe('K06-CL-VT26@1',n,(cond,),tuple(v for v in ('actual_assisted_result','actual_immediate_independent_result','actual_delayed_independent_result','actual_independent_transfer_result') if v!=cond))
        self.probe('K06-CL-VT40@1','edit',('duration_compensation_edit_permission','protected_total_duration','protected_note_text','compensation_scope','current_exact_grant'))
        self.probe('K06-CL-VT51@1','change_intent',('confirmed_criterion_change',),('evaluation_standard_change_permission',))
    def test_acoustics_boundaries(self):
        for i,n,req,exc in [
          ('K07-CL-AC06@1','grid',('positive_fft_length','positive_sample_rate'),('actual_sample_count','independent_resolution_evidence')),
          ('K07-CL-AC12@1','reported',('iso226_2023_scope','continuous_pure_tones','binaural_free_progressive_plane_wave','otologically_normal_age_18_25'),('independent_equal_loudness_response',)),
          ('K07-CL-AC20@1','coherent',('same_frequency_coherent_pressure','relative_complex_phase'),('mean_cross_terms_zero',)),
          ('K07-CL-AC20@1','incoherent',('mean_cross_terms_zero','common_rms_window'),('relative_complex_phase',)),
          ('K07-CL-AC25@1','personal',('who_itu_personal_device_scope','weekly_reference_quantity_and_window'),('niosh_occupational_scope','complete_calibrated_level_weighting_duration_record')),
          ('K07-CL-AC25@1','actual',('current_applicable_reference_scope','complete_calibrated_level_weighting_duration_record','exact_exposure_quantity_definition'),()),
          ('K07-CL-AC27@1','disambiguate',('independent_broadband_arrival_event','same_event_identity','calibrated_common_clock'),()),
          ('K07-CL-AC43@1','t20',('t20_valid_decay_fit_interval','declared_frequency_band','noise_floor_review'),('edt_valid_decay_fit_interval','t30_valid_decay_fit_interval')),
          ('K07-CL-AC44@1','itd',('right_minus_left_time_convention','common_clock'),('left_over_right_level_convention',)),
          ('K07-CL-AC47@1','combined',('covariance_matrix','sensitivity_coefficients'),('positive_coverage_factor',)),
          ('K07-CL-AC49@1','dose',('complete_calibrated_weighted_level_time_record','exact_quantity_definition','current_applicable_exposure_scope'),()),
          ('K07-CL-AC51@1','actual',('independent_existing_loop_frequency_phase_response','actual_stability_evidence'),('closed_return_path',))
        ]:self.probe(i,n,req,exc)
    def test_safety_and_use_contracts(self):
        for i,n,req,word in [
          ('K06-CL-VT06@1','stop_route','new_discomfort_report','stop'),
          ('K06-CL-VT28@1','emergency_route','severe_breathing_difficulty_report','immediately'),
          ('K06-CL-VT28@1','stop_route','new_pain_or_obvious_abnormality_report','pause'),
          ('K06-CL-VT55@1','emergency_route','severe_breathing_difficulty_report','priority'),
          ('K06-CL-VT57@1','resumption_review','current_qualified_professional_advice_scope','cannot clear'),
          ('K07-CL-AC17@1','stop_route','sudden_hearing_loss_report','immediate'),
          ('K07-CL-AC26@1','urgent_route','sudden_hearing_loss_report','immediate'),
          ('K07-CL-AC41@1','stop_route','sudden_hearing_loss_report','immediate'),
        ]:
            r=self.probe(i,n,(req,));self.assertIn(word,r['target_contract']['scope_and_interpretation_note'].lower())
        uses=tc.authority_registry(bm.HERE/'w7-authority.tsv');self.assertEqual(len(uses),9)
        for (i,n),u in uses.items():
            r=self.probe(i,n,tuple(tc.AUTH_SCOPE)+tuple(u['permissions']))
            self.assertEqual(r['requested_use'],n)
            self.assertEqual({x['kind'] for x in r['conditions'] if x['required'] and x['category']=='AUTHORITY'},set(u['permissions'])|set(u['shared_constraints']))
    def test_retrieval_and_determinism(self):
        for lang in c.LANGS:
            for terms,pos,neg in [(['vocal_training','learning_retention'],'K06-CL-VT26@1','K07-CL-AC27@1'),(['acoustics','stationarity'],'K07-CL-AC32@1','K06-CL-VT28@1'),(['acoustics','performance_safety'],'K07-CL-AC25@1','K06-CL-VT11@1')]:
                q=c.query(self.d,terms,lang);self.assertIn(pos,q['matched_roots']);self.assertNotIn(neg,q['matched_roots']);self.assertEqual(q['acceptedClaims'],0);self.assertFalse(q['dispatch_authorized'])
        self.assertEqual(c.digest(self.d),c.digest(c.build(additional_owners=OWNERS)))
