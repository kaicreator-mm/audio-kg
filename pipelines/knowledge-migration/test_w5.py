"""W5 candidate mapping and cumulative preservation checks."""
import collections,json,unittest
import catalog as c
import target_contracts as tc
import batch_mappings as bm
OWNERS=('K01','K02','K03','K10','K11','K12','K15')
class W5(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior=c.build(additional_owners=('K01','K10','K11','K12','K15'))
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
        self.assertEqual(r['acceptedClaims'],0)
        return r
    def test_exact_coverage(self):
        self.assertEqual(c.digest(self.prior),'c6750141f56b7048ad9141ad81a99594c7f300a9b9f1bb844732e9a7e4f6090f')
        self.assertTrue(all(self.d['claims'][i]==r for i,r in self.prior['claims'].items()))
        self.assertEqual(len(self.d['claims']),526)
        self.assertEqual(len(set(self.d['claims'])|set(self.pilot)),541)
        new=collections.Counter(i[:3] for i,r in self.d['claims'].items() if r['mapping']['mapping_origin']=='W5_PROPOSED')
        self.assertEqual(new,{'K02':55,'K03':57})
        for owner in ('K02','K03'):
            expected={i for i,r in self.rec.items() if r['type']=='Claim' and r['owner']==owner}
            self.assertEqual({i for i in self.d['claims'] if i.startswith(owner+'-')},expected)
            self.assertEqual(len(expected),58)
        self.assertIn('K02-CL-CO-07@1',self.d['claims'])
        self.assertNotIn('K02-CL-CO-07@1',self.d['external_required_mappings'])
        self.assertEqual(sum(v=='UNMIGRATED_REQUIRED' for v in self.d['external_required_mappings'].values()),9)
    def test_frozen_source_and_cases(self):
        d=self.d;owned={c.ref(r) for p in self.packs if p['owner'] in d['owners'] for r in p['records']}
        self.assertTrue(owned<=set(d['records']))
        self.assertTrue(all(self.rec[i]==r for i,r in d['records'].items()))
        self.assertEqual(d['edges'],[e for e in self.edges if e['from'] in owned or e['to'] in owned])
        self.assertEqual(d['bindings'],[b for b in self.bindings if b['view'] in owned or b['claim'] in d['claims']])
        self.assertEqual(d['required_edges'],[e for e in self.edges if e['type']=='requires' and e['from'] in d['required_closure']])
        self.assertEqual(d['closure_support_edges'],[e for e in self.edges if e['type']=='supported_by' and e['from'] in d['required_closure']])
        for i,row in d['claims'].items():
            self.assertEqual(row['requires'],sorted(e['to'] for e in self.edges if e['type']=='requires' and e['from']==i))
            if i[:3] not in ('K02','K03'):continue
            gs={j for j,v in self.rec.items() if v['type']=='CaseGroup' and v['claim']==i}
            vs={j for j,v in self.rec.items() if v['type']=='CaseView' and v['group'] in gs}
            self.assertEqual(set(row['case_group_refs']),gs)
            self.assertEqual(set(row['case_view_refs']),vs);self.assertEqual(len(vs),4)
            self.assertEqual(set(row['case_binding_ids']),{b['id'] for b in self.bindings if b['view'] in vs})
            self.assertTrue(all(self.rec[v]['evidenceKind']=='SYNTHETIC_EXPECTED_NOT_OBSERVED' for v in vs))
            m=row['mapping']
            if m['mapping_origin']=='W5_PROPOSED':
                for k,v in [('statement',self.rec[i]['statement']),('limits',self.rec[i]['limits']),('condition',self.rec[row['context_ref']]['condition'])]:
                    self.assertEqual(c.restore(m['source_views'][k]),v)
            else:
                for k in ('semantic','scope','annotation'):self.assertEqual(m[k],self.pilot[i][k])
        self.assertEqual(sum(len(r['case_view_refs']) for r in d['claims'].values()),2164)
    def test_all_selected_targets(self):
        count=0
        for i,row in self.d['claims'].items():
            m=row['mapping']
            if m['mapping_origin']!='W5_PROPOSED':continue
            self.assertIsNone(m['symbolic_operation']);self.assertEqual(m['candidate_proxies'],[])
            union=set()
            for n,s in m['target_variants'].items():
                r=self.selected(i,n);count+=1
                actual={x['kind'] for x in r['conditions'] if x['required']}
                self.assertEqual(actual,set(s['required_conditions']))
                self.assertTrue(all(x['state']=='UNKNOWN' for x in r['conditions']))
                union.update(actual)
            self.assertEqual(union,{x['kind'] for x in m['conditions']})
        self.assertGreater(count,336)
    def test_professional_boundaries(self):
        rows=[
        ('K02-CL-CO-06@1','perfect',('english_declared_accent','actual_pronunciation_pair','stressed_nucleus_coda_equal','distinct_onsets'),('stressed_vowel_relation',)),
        ('K02-CL-CO-09@1','range',('actual_register','minimum_maximum_pitch'),('singer_specific_range_and_phrase_evidence',)),
        ('K02-CL-CO-11@1','pac',('confirmed_phrase_ending','dominant_tonic_roles','both_root_position','tonic_highest_voice'),('relative_cadential_strength',)),
        ('K02-CL-CO-13@1','diatonic',('key_and_degree_axis','spelled_degrees'),('signed_semitone_intervals',)),
        ('K02-CL-CO-21@1','elision',('stable_syllable_and_note_ids','declared_elision','multiple_syllables_one_note'),('one_syllable_multiple_notes',)),
        ('K02-CL-CO-37@1','adapt',('lyric_adaptation_permission','current_exact_grant','frozen_melody_identity','syllable_note_binding','declared_endpoint_constraints','declared_language','independent_semantic_reference','actual_surface_pronunciation','native_listener_intelligibility'),()),
        ('K02-CL-CO-38@1','recognition',('independent_audio_word_identification','valid_response_denominator','unassisted_recognition_task','separate_assistance_conditions'),('native_listener_naturalness_rubric',)),
        ('K02-CL-CO-44@1','empty',('finite_declared_domain','all_hard_rules','exhaustive_enumeration','no_feasible_candidate'),('explicit_constraint_change_approval',)),
        ('K02-CL-CO-52@1','hard_gate',('declared_hard_constraints','candidate_values'),('publication_permission','independent_comparable_listening_evaluation')),
        ('K02-CL-CO-62@1','reported',('historical_myanmar_source_scope','original_term_and_mode','hypothesis_locator'),('independent_lyrics_recording_and_native_listener_evidence',)),
        ('K03-CL-AR01@1','bb',('ordinary_bb_clarinet','written_pitch_register','down_major_second','spelling'),('down_minor_third',)),
        ('K03-CL-AR03@1','octave_change',('protected_pitch_edit_permission','current_exact_grant','exact_instrument_variant','declared_transposition','written_range'),()),
        ('K03-CL-AR06@1','capacity',('stable_player_ids','half_open_active_intervals','declared_monophonic_capacity','concurrent_assignment'),('confirmed_double_stop_fingerings_span_dynamic',)),
        ('K03-CL-AR12@1','pedal_gate',('double_action_pedal_harp','simultaneous_written_letters','shared_letter_pedal_state'),('enharmonic_respelling_permission',)),
        ('K03-CL-AR20@1','mean_activity',('positive_window_duration','clipped_active_intervals','time_weighted_polyphony'),('counted_attack_events',)),
        ('K03-CL-AR28@1','clave',('declared_clave_model','two_bar_attack_positions','direction_phase'),('three_three_two_grouping',)),
        ('K03-CL-AR36@1','gate',('individual_confirmed_phrase_limit','individual_minimum_breath_gap','continuous_active_intervals'),('player_rotation_permission',)),
        ('K03-CL-AR49@1','import',('recording_import_permission','current_exact_grant'),('documented_local_practice',)),
        ('K03-CL-AR55@1','writeback',('source_writeback_permission','current_exact_grant','protected_field_evidence','exact_source_derivative_identity'),('listening_copy_permission',)),
        ('K03-CL-AR56@1','bass',('modern_bb_bass_clarinet_treble','down_fourteen_semitones'),('down_two_semitones',)),
        ('K03-CL-AR57@1','gate',('same_player_identity','common_timebase','previous_end_next_start','confirmed_required_change_time'),()),
        ]
        for i,n,req,exc in rows:
            with self.subTest(i=i,n=n):self.selected(i,n,req,exc)
    def test_authority_contracts(self):
        uses=tc.authority_registry(bm.HERE/'w5-authority.tsv')
        self.assertEqual(len(uses),11)
        for (i,n),u in uses.items():
            r=self.selected(i,n,tuple(tc.AUTH_SCOPE)+tuple(u['permissions']))
            self.assertEqual(r['requested_use'],n)
            self.assertEqual({x['kind'] for x in r['conditions'] if x['required'] and x['category']=='AUTHORITY'},set(u['permissions'])|set(u['shared_constraints']))
    def test_cumulative_concepts_and_retrieval(self):
        used={v for r in self.d['claims'].values() for v in c.concepts(r['mapping'])}
        self.assertEqual(used,set(self.d['concept_registry']))
        for lang in c.LANGS:
            for context in sorted(c.CONTEXTS):
                for concept in sorted(used):
                    q=c.query(self.d,[concept],lang,context)
                    self.assertTrue(q['matched_roots']);self.assertFalse(q['dispatch_authorized'])
                    self.assertFalse(q['rights_authorized']);self.assertEqual(q['acceptedClaims'],0)
                    self.assertTrue(all(q['root_states'][i]=='INSUFFICIENT_EVIDENCE' for i in q['review_roots']))
            for terms,pos,neg in [
              (['rhyme','phonology'],'K02-CL-CO-06@1','K03-CL-AR56@1'),
              (['motif','rhythm'],'K02-CL-CO-14@1','K03-CL-AR12@1'),
              (['transposing_instrument','music_notation'],'K03-CL-AR56@1','K02-CL-CO-06@1'),
              (['texture','statistics'],'K03-CL-AR20@1','K02-CL-CO-45@1')]:
                q=c.query(self.d,terms,lang)
                self.assertIn(pos,q['matched_roots']);self.assertNotIn(neg,q['matched_roots'])
    def test_deterministic(self):self.assertEqual(c.digest(self.d),c.digest(c.build(additional_owners=OWNERS)))
if __name__=='__main__':unittest.main()
