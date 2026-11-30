"""W4 authored candidate contract and exact-source integration regressions."""
import collections,json,pathlib,unittest
import catalog as c
OWNERS=('K01','K10','K11','K12','K15')
class W4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior=c.build(additional_owners=OWNERS[1:]);cls.d=c.build(additional_owners=OWNERS)
        idx=json.loads((c.ROOT/'queries/integration/controller-input.json').read_text())
        cls.packs=[json.loads((c.ROOT/e['pack']).read_text()) for e in idx['entries']]
        cls.rec={c.ref(r):r for p in cls.packs for r in p['records']}
        cls.edges=[e for p in cls.packs for e in p['edges']]
        cls.bindings=[b for p in cls.packs for b in p['bindings']]
        cls.pilot=json.loads((c.ROOT/'pipelines/music-analysis/knowledge-consumption-overlay.json').read_text())['claims']
    def selected(self,short,n,req=(),exc=()):
        r=c.describe(self.d,'K01-CL-'+short+'@1',n)['selected_target']
        cond={x['kind']:x['selected_state'] for x in r['conditions']}
        self.assertTrue(all(cond.get(k)=='REQUIRED_UNKNOWN' for k in req),(short,n,req,cond))
        self.assertTrue(all(cond.get(k)=='NOT_REQUIRED_FOR_SELECTED_TARGET' for k in exc),(short,n,exc,cond))
        self.assertFalse(r['dispatch_authorized']);self.assertFalse(r['rights_authorized']);self.assertEqual(r['acceptedClaims'],0)
        return r
    def test_exact_coverage_and_previous_catalog(self):
        self.assertEqual(c.digest(self.prior),'dbe1d842da044ff450963fa50f0ba4bcfe7879ee876be32ba642e3c42eb2153d')
        self.assertTrue(all(self.d['claims'][i]==r for i,r in self.prior['claims'].items()))
        self.assertEqual(len(self.d['claims']),410)
        self.assertEqual(len(set(self.d['claims'])|set(self.pilot)),429)
        k01={i for i,r in self.rec.items() if r['type']=='Claim' and r['owner']=='K01'}
        self.assertEqual({i for i in self.d['claims'] if i.startswith('K01-')},k01)
        self.assertEqual(len(k01),132)
        self.assertEqual(sum(self.d['claims'][i]['mapping']['mapping_origin']=='W4_PROPOSED' for i in k01),127)
        self.assertEqual(sum(self.d['claims'][i]['mapping']['mapping_origin']=='R10_PILOT_EXACT' for i in k01),5)
    def test_all_source_cases_and_dependencies(self):
        d=self.d;owned={c.ref(r) for p in self.packs if p['owner'] in d['owners'] for r in p['records']}
        self.assertTrue(owned<=set(d['records']))
        self.assertTrue(all(self.rec[i]==r for i,r in d['records'].items()))
        self.assertEqual(d['edges'],[e for e in self.edges if e['from'] in owned or e['to'] in owned])
        self.assertEqual(d['bindings'],[b for b in self.bindings if b['view'] in owned or b['claim'] in d['claims']])
        self.assertEqual(d['required_edges'],[e for e in self.edges if e['type']=='requires' and e['from'] in d['required_closure']])
        self.assertEqual(d['closure_support_edges'],[e for e in self.edges if e['type']=='supported_by' and e['from'] in d['required_closure']])
        groups=collections.Counter()
        for i,row in d['claims'].items():
            gs={j for j,v in self.rec.items() if v['type']=='CaseGroup' and v['claim']==i}
            vs={j for j,v in self.rec.items() if v['type']=='CaseView' and v['group'] in gs}
            self.assertEqual(set(row['case_group_refs']),gs);self.assertEqual(set(row['case_view_refs']),vs)
            self.assertEqual(len(vs),4*len(gs))
            self.assertEqual(set(row['case_binding_ids']),{b['id'] for b in self.bindings if b['view'] in vs})
            self.assertTrue(all(self.rec[v]['evidenceKind']=='SYNTHETIC_EXPECTED_NOT_OBSERVED' for v in vs))
            self.assertEqual(row['requires'],sorted(e['to'] for e in self.edges if e['from']==i and e['type']=='requires'))
            if i.startswith('K01-'):groups[len(gs)]+=1
            m=row['mapping']
            if m['mapping_origin']=='W4_PROPOSED':
                raw=self.rec[i];ctx=self.rec[row['context_ref']]
                for k,value in [('statement',raw['statement']),('limits',raw['limits']),('condition',ctx['condition'])]:
                    self.assertEqual(c.restore(m['source_views'][k]),value)
        self.assertEqual(groups,{1:117,2:15})
        self.assertEqual(sum(len(x['case_view_refs']) for x in d['claims'].values()),1700)
    def test_every_new_target_review_only(self):
        count=0
        for i,row in self.d['claims'].items():
            m=row['mapping']
            if m['mapping_origin']!='W4_PROPOSED':continue
            self.assertTrue(m['candidate_inputs'] and m['split_proposal'])
            self.assertIsNone(m['symbolic_operation']);self.assertEqual(m['candidate_proxies'],[])
            seen=set()
            for n,v in m['target_variants'].items():
                r=self.selected(i[7:-2],n);count+=1
                actual={x['kind'] for x in r['conditions'] if x['required']}
                self.assertEqual(actual,set(v['required_conditions']))
                seen.update(actual)
                self.assertTrue(all(x['state']=='UNKNOWN' for x in r['conditions']))
                self.assertNotIn(v['kind'],('INTENT','AUTHORITY'))
            self.assertEqual(seen,{x['kind'] for x in m['conditions']})
        self.assertGreaterEqual(count,381)
    def test_professional_boundaries(self):
        cases=[
            ('01-05-01','compound_name',('full_directed_degree','full_semitone_distance','actual_register'),('reversed_endpoints',)),
            ('02-05-01','frequency_comparison',('same_positive_reference','ratio_three_two','seven_tet_semitones'),()),
            ('03-04-01','modulation',('sustained_new_center','cadential_context','competing_interpretations'),('return_to_prior_center',)),
            ('03-06-01','descending',('traditional_exercise_model','spelled_natural_minor','descending_direction'),('raised_sixth_seventh',)),
            ('04-04-02','bar_seconds',('positive_bpm','declared_beat_unit','actual_beats_per_bar','constant_tempo'),()),
            ('04-06-03','preserve_group',('original_nested_group_identity','ordered_local_ratios'),('host_format_group_and_duration_roundtrip',)),
            ('05-12-01','inversion',('known_root','actual_lowest_pitch','bass_is_triad_member'),('bass_nonmember',)),
            ('05-14-02','function',('original_spelling','actual_resolution_and_key'),()),
            ('06-09-02','strict',('strict_classroom_mode','leading_tone_up_to_tonic'),('allowed_leading_tone_exception',)),
            ('06-14-02','lower_counterpoint',('s248_rule_set','upper_cantus','lower_voice_two_three_suspension','consonant_preparation','tie_continuation','downward_step_resolution'),('s236_rule_set','lower_cantus')),
            ('06-16-02','exercise_gate',('assigned_range','actual_note_register'),('independent_singer_specific_range_evidence',)),
            ('07-08-01','pac',('actual_phrase_ending','dominant_tonic_roles','both_root_position','tonic_in_highest_voice'),()),
            ('07-08-02','iac',('actual_phrase_ending','dominant_tonic_roles','pac_condition_not_met'),('non_authentic_chord_roles',)),
            ('08-05-01','normal_measure',('stable_voice_identity','per_voice_onsets_and_durations','gap_overlap_coverage'),('declared_pickup_or_irregular_measure',)),
            ('08-06-02','roundtrip',('exact_host_format_version','all_protected_sound_and_visual_fields'),()),
            ('09-07-02','prime',('original_and_i0_sets','all_unwrapped_rotations','minimum_outer_span','same_f_or_r_full_comparison_key','equivalent_start_policy','zero_normalization'),('catalog_representation_difference',)),
            ('09-08-02','independent_recount',('all_unordered_distinct_pairs','min_d_twelve_minus_d','per_class_recount'),('n_choose_two',)),
            ('09-10-01','forte_first',('equal_minimum_outer_span','forte_first_to_second','first_comparison_decisive'),('rahn_first_to_penultimate','declared_full_tie_convention'))
        ]
        for ref,n,req,exc in cases:
            with self.subTest(ref=ref,variant=n):self.selected(ref,n,req,exc)
    def test_professional_retrieval(self):
        cases=[
          (['temperament','interval'],'02-05-01','09-05-03'),
          (['tuplet','music_notation'],'04-06-03','03-04-01'),
          (['counterpoint','voice_leading'],'06-14-02','04-04-02'),
          (['cadence','voice_leading'],'07-08-01','09-08-01'),
          (['twelve_tone','pitch_class_set'],'09-09-01','05-04-02')]
        for lang in c.LANGS:
            for concepts,pos,neg in cases:
                q=c.query(self.d,concepts,lang)
                self.assertIn('K01-CL-'+pos+'@1',q['matched_roots'])
                self.assertNotIn('K01-CL-'+neg+'@1',q['matched_roots'])
                self.assertFalse(q['dispatch_authorized'])
    def test_cumulative_registered_concept_retrieval(self):
        used={v for row in self.d['claims'].values() for v in c.concepts(row['mapping'])}
        self.assertTrue(used<=set(self.d['concept_registry']))
        count=0
        for lang in c.LANGS:
            for context in sorted(c.CONTEXTS):
                for concept in sorted(used):
                    q=c.query(self.d,[concept],lang,context);count+=1
                    self.assertTrue(q['matched_roots']);self.assertFalse(q['dispatch_authorized'])
                    self.assertFalse(q['rights_authorized']);self.assertEqual(q['acceptedClaims'],0)
                    self.assertTrue(all(q['root_states'][i]=='INSUFFICIENT_EVIDENCE' for i in q['review_roots']))
        self.assertEqual(count,3200)
        q=c.query(self.d,['frequency'],'my')
        self.assertIn('K01-CL-02-04-01@1',q['matched_roots'])
        q=c.query(self.d,['functional_tonality'],'my')
        self.assertIn('K01-CL-05-05-01@1',q['matched_roots'])
    def test_deterministic_export(self):
        self.assertEqual(c.digest(self.d),c.digest(c.build(additional_owners=OWNERS)))
if __name__=='__main__':unittest.main()
