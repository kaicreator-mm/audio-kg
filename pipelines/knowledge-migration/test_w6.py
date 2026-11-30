"""W6 review-only contracts, source fidelity and cumulative regression."""
import collections,json,unittest
import catalog as c
import batch_mappings as bm
import target_contracts as tc
OWNERS=('K01','K02','K03','K04','K05','K10','K11','K12','K15')
class W6(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior=c.build(additional_owners=tuple(o for o in OWNERS if o not in ('K04','K05')))
        cls.d=c.build(additional_owners=OWNERS)
        idx=json.loads((c.ROOT/'queries/integration/controller-input.json').read_text())
        cls.packs=[json.loads((c.ROOT/e['pack']).read_text()) for e in idx['entries']]
        cls.rec={c.ref(r):r for p in cls.packs for r in p['records']}
        cls.edges=[e for p in cls.packs for e in p['edges']]
        cls.bindings=[b for p in cls.packs for b in p['bindings']]
        cls.pilot=json.loads((c.ROOT/'pipelines/music-analysis/knowledge-consumption-overlay.json').read_text())['claims']
    def selected(self,i,n,req=(),exc=()):
        r=c.describe(self.d,i,n)['selected_target']
        cond={x['kind']:x['selected_state'] for x in r['conditions']}
        self.assertTrue(all(cond.get(k)=='REQUIRED_UNKNOWN' for k in req),(i,n,req,cond))
        self.assertTrue(all(cond.get(k)=='NOT_REQUIRED_FOR_SELECTED_TARGET' for k in exc),(i,n,exc,cond))
        self.assertFalse(r['dispatch_authorized']);self.assertFalse(r['rights_authorized'])
        self.assertEqual(r['acceptedClaims'],0);self.assertEqual(r['status'],'REVIEW_ONLY_UNVERIFIED')
        return r
    def test_exact_coverage_and_predecessor(self):
        self.assertEqual(c.digest(self.prior),'d74736be09b148f9923a80b99e5d12d5e84c81f9bb381bbf0e21090a6175d24f')
        self.assertTrue(all(self.d['claims'][i]==r for i,r in self.prior['claims'].items()))
        self.assertEqual(len(self.d['claims']),652)
        self.assertEqual(len(set(self.d['claims'])|set(self.pilot)),662)
        self.assertEqual(collections.Counter(i[:3] for i,r in self.d['claims'].items() if r['mapping']['mapping_origin']=='W6_PROPOSED'),{'K04':60,'K05':61})
        for owner,count in [('K04',60),('K05',66)]:
            expected={i for i,r in self.rec.items() if r['type']=='Claim' and r['owner']==owner}
            self.assertEqual({i for i in self.d['claims'] if i.startswith(owner+'-')},expected)
            self.assertEqual(len(expected),count)
        self.assertEqual(sum(v=='UNMIGRATED_REQUIRED' for v in self.d['external_required_mappings'].values()),9)
    def test_frozen_source_and_cases(self):
        d=self.d;owned={c.ref(r) for p in self.packs if p['owner'] in d['owners'] for r in p['records']}
        self.assertTrue(owned<=set(d['records']))
        self.assertTrue(all(self.rec[i]==r for i,r in d['records'].items()))
        self.assertEqual(d['edges'],[e for e in self.edges if e['from'] in owned or e['to'] in owned])
        self.assertEqual(d['bindings'],[b for b in self.bindings if b['view'] in owned or b['claim'] in d['claims']])
        self.assertEqual(d['required_edges'],[e for e in self.edges if e['type']=='requires' and e['from'] in d['required_closure']])
        self.assertEqual(d['closure_support_edges'],[e for e in self.edges if e['type']=='supported_by' and e['from'] in d['required_closure']])
        groups=collections.defaultdict(set);views=collections.defaultdict(set)
        for i,r in self.rec.items():
            if r['type']=='CaseGroup':groups[r['claim']].add(i)
            if r['type']=='CaseView':views[r['group']].add(i)
        for i,row in d['claims'].items():
            gs=groups[i];vs=set().union(*(views[g] for g in gs))
            self.assertEqual(set(row['case_group_refs']),gs);self.assertEqual(set(row['case_view_refs']),vs)
            self.assertEqual(len(vs),4*len(gs))
            self.assertEqual(row['requires'],sorted(e['to'] for e in self.edges if e['type']=='requires' and e['from']==i))
            if i[:3] not in ('K04','K05'):continue
            self.assertEqual(len(gs),1);self.assertEqual(len(vs),4)
            self.assertEqual(set(row['case_binding_ids']),{b['id'] for b in self.bindings if b['view'] in vs})
            self.assertTrue(all(self.rec[v]['evidenceKind']=='SYNTHETIC_EXPECTED_NOT_OBSERVED' for v in vs))
            m=row['mapping']
            if m['mapping_origin']=='W6_PROPOSED':
                for k,v in [('statement',self.rec[i]['statement']),('limits',self.rec[i]['limits']),('condition',self.rec[row['context_ref']]['condition'])]:
                    self.assertEqual(c.restore(m['source_views'][k]),v)
            else:
                for k in ('semantic','scope','annotation'):self.assertEqual(m[k],self.pilot[i][k])
        self.assertEqual(sum(len(r['case_view_refs']) for r in d['claims'].values()),2668)
    def test_all_new_targets_review_only(self):
        count=0
        for i,row in self.d['claims'].items():
            m=row['mapping']
            if m['mapping_origin']!='W6_PROPOSED':continue
            self.assertIsNone(m['symbolic_operation']);self.assertEqual(m['candidate_proxies'],[])
            union=set()
            for n,s in m['target_variants'].items():
                r=self.selected(i,n);count+=1
                actual={x['kind'] for x in r['conditions'] if x['required']}
                self.assertEqual(actual,set(s['required_conditions']))
                self.assertTrue(all(x['state']=='UNKNOWN' for x in r['conditions']))
                union.update(actual)
            self.assertEqual(union,{x['kind'] for x in m['conditions']})
        self.assertGreaterEqual(count,363)
    def test_professional_boundaries(self):
        cases=[
          ('K04-CL-PF03@1','rate',('declared_beat_unit','positive_bpm'),('current_player_task_capacity','new_pain_or_discomfort_report')),
          ('K04-CL-PF04@1','target',('exact_score_event_capture_reference','actual_target_speed_retest'),('actual_slow_speed_result',)),
          ('K04-CL-PF06@1','relative_sync',('shared_event_ids','common_clock','role_pair_onset_differences'),('corresponding_ioi',)),
          ('K04-CL-PF11@1','ratio',('same_original_take','positive_uniform_gain','nonzero_reference_amplitude','no_clipping'),('independent_performance_action_evidence',)),
          ('K04-CL-PF21@1','xml',('musicxml4_scope','declared_beat_unit','quarter_note_rate_conversion'),('dotted_quarter_beat',)),
          ('K04-CL-PF39@1','correction',('same_event_and_receiver','calibrated_shared_clock','known_one_way_path_direction','applicable_stable_path_model','arrival_difference'),('independent_source_clock_path_reference',)),
          ('K04-CL-PF47@1','fallback',('current_monitor_failure','preconfirmed_safe_fallback','current_safety_assessment','responsible_person_confirmation'),()),
          ('K04-CL-PF57@1','subdivision',('matched_shared_beat_ids','common_clock','role_specific_planned_subdivision','actual_subdivision_events'),('shared_beat_offsets',)),
          ('K05-CL-VS06@1','difference',('same_pressure_reference','same_time_window','declared_measurement_locations','compatible_pressure_units'),('qualified_independent_pressure_measurement',)),
          ('K05-CL-VS07@1','resistance',('declared_steady_mean_model','same_pressure_reference','same_time_window','positive_flow','compatible_units'),()),
          ('K05-CL-VS10@1','period',('integer_frequency_synthetic_model','nonzero_components','common_frequency_unit','greatest_common_divisor'),('independent_listener_pitch_evidence','qualified_independent_source_observation')),
          ('K05-CL-VS22@1','error',('same_time_window','positive_valid_frequency_pair','independent_reference_identity'),('exact_estimator_version',)),
          ('K05-CL-VS25@1','cycle_dose',('declared_voiced_intervals','valid_timebase','constant_positive_f0'),()),
          ('K05-CL-VS35@1','proxy',('occlusion_zero_oral_flow','pressure_equilibrium_assumption','valid_plateau'),('qualified_professional_protocol_evidence',)),
          ('K05-CL-VS36@1','efficiency',('positive_aerodynamic_power','total_radiated_sound_power','same_window','compatible_units','same_pressure_reference'),()),
          ('K05-CL-VS43@1','reported',('documented_mon_language_scope','original_register_term'),('qualified_mechanism_observation',)),
          ('K05-CL-VS48@1','singing',('independent_language_specific_sung_meaning_reference','multicue_pronunciation_evidence'),('study_and_indicator_limits',)),
          ('K05-CL-VS50@1','jitter',('valid_adjacent_period_pairs','positive_mean_period'),('valid_adjacent_amplitude_pairs','positive_mean_amplitude')),
          ('K05-CL-VS52@1','spl',('positive_rms_pressure_pa','reference_twenty_micropascal','pressure_calibration'),()),
          ('K05-CL-VS64@1','estimate_reference',('same_time_window','positive_reference_estimate_hz','same_frequency_units','independent_reference_identity'),('positive_target_estimate_hz',)),
          ('K05-CL-VS65@1','alignment',('same_event_identity','independently_calibrated_clocks','applicable_offset_model'),()),
        ]
        for i,n,req,exc in cases:
            with self.subTest(i=i,n=n):self.selected(i,n,req,exc)
    def test_risk_route_contracts_not_execution(self):
        for i,n,required,word in [
            ('K04-CL-PF03@1','qualification','current_symptom_assessment','stop'),
            ('K04-CL-PF47@1','fallback','current_safety_assessment','stop'),
            ('K04-CL-PF48@1','stop_route','new_ear_symptom_or_abnormal_sound_or_exposure_report','stopping'),
            ('K04-CL-PF52@1','stop_route','new_pain_or_numbness_report','stop'),
            ('K05-CL-VS26@1','emergency_route','severe_breathing_difficulty_report','priority'),
            ('K05-CL-VS54@1','emergency_route','severe_breathing_difficulty_report','priority'),
            ('K05-CL-VS54@1','stop_route','other_new_risk_report','clearance'),
            ('K05-CL-VS55@1','resumption_review','qualified_current_assessment','not tissue recovery'),
            ('K05-CL-VS66@1','new_test','current_risk_report_review','blocks'),
            ('K05-CL-VS66@1','emergency_route','severe_risk_or_breathing_difficulty_report','precedence'),
        ]:
            r=self.selected(i,n,(required,))
            self.assertIn(word,r['target_contract']['scope_and_interpretation_note'].lower())
        self.selected('K05-CL-VS66@1','offline',('existing_recording_analysis_permission','offline_existing_recording_identity'),('new_participant_test_permission','qualified_current_risk_assessment'))
        self.selected('K05-CL-VS66@1','new_test',('new_participant_test_permission','qualified_current_risk_assessment','current_risk_report_review'),('existing_recording_analysis_permission',))
    def test_use_contracts(self):
        uses=tc.authority_registry(bm.HERE/'w6-authority.tsv')
        self.assertEqual(len(uses),6)
        for (i,n),u in uses.items():
            r=self.selected(i,n,tuple(tc.AUTH_SCOPE)+tuple(u['permissions']))
            self.assertEqual(r['requested_use'],n)
            self.assertEqual({x['kind'] for x in r['conditions'] if x['required'] and x['category']=='AUTHORITY'},set(u['permissions'])|set(u['shared_constraints']))
    def test_concept_matrix_and_retrieval(self):
        used={v for r in self.d['claims'].values() for v in c.concepts(r['mapping'])}
        self.assertEqual(used,set(self.d['concept_registry']))
        count=0
        for lang in c.LANGS:
            for context in sorted(c.CONTEXTS):
                for concept in sorted(used):
                    q=c.query(self.d,[concept],lang,context);count+=1
                    self.assertTrue(q['matched_roots']);self.assertFalse(q['dispatch_authorized']);self.assertFalse(q['rights_authorized']);self.assertEqual(q['acceptedClaims'],0)
                    self.assertTrue(all(q['root_states'][i]=='INSUFFICIENT_EVIDENCE' for i in q['review_roots']))
            for terms,pos,neg in [
                (['ensemble_coordination','timebase'],'K04-CL-PF39@1','K05-CL-VS43@1'),
                (['voice_measurement','phonation'],'K05-CL-VS50@1','K04-CL-PF39@1'),
                (['performance_safety','vocal_physiology'],'K05-CL-VS54@1','K04-CL-PF14@1'),
                (['source_filter','frequency'],'K05-CL-VS40@1','K04-CL-PF33@1')
            ]:
                q=c.query(self.d,terms,lang)
                self.assertIn(pos,q['matched_roots']);self.assertNotIn(neg,q['matched_roots'])
        self.assertEqual(count,3776)
    def test_deterministic(self):
        self.assertEqual(c.digest(self.d),c.digest(c.build(additional_owners=OWNERS)))
if __name__=='__main__':unittest.main()
