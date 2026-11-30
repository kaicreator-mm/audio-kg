"""G05 W2/W3 bounded candidate migration; no runtime dispatch."""
import collections,copy,json,pathlib,tempfile,unittest
from unittest.mock import patch
import catalog as c
import batch_mappings as bm
import target_contracts as tc
OWNERS=('K10','K11','K12','K15')
class W23(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w1=c.build();cls.w2=c.build(additional_owners=('K12','K15'));cls.d=c.build(additional_owners=OWNERS)
        cls.pilot=json.loads((c.ROOT/'pipelines/music-analysis/knowledge-consumption-overlay.json').read_text())['claims']
        idx=json.loads((c.ROOT/'queries/integration/controller-input.json').read_text())
        cls.packs=[json.loads((c.ROOT/e['pack']).read_text()) for e in idx['entries']]
        cls.rec={c.ref(r):r for p in cls.packs for r in p['records']}
        cls.edges=[e for p in cls.packs for e in p['edges']]
        cls.bindings=[b for p in cls.packs for b in p['bindings']]
    def selected(self,ref,variant):
        result=c.describe(self.d,ref,variant)['selected_target']
        self.assertEqual(result['status'],'REVIEW_ONLY_UNVERIFIED');self.assertEqual(result['acceptedClaims'],0)
        self.assertFalse(result['rights_authorized']);self.assertFalse(result['dispatch_authorized'])
        return {x['kind']:x['category'] for x in result['conditions'] if x['required']},result
    def test_exact_w1_and_w2_coverage(self):
        self.assertEqual(c.digest(self.w1),'d42cea1ceafbedde1222d253f079fd9ae17126b36dda432198f3bbb7b3c927ad')
        self.assertEqual(len(self.w2['claims']),164)
        self.assertEqual(collections.Counter(i[:3] for i in self.d['claims']),{'K10':54,'K11':60,'K12':54,'K13':20,'K15':48,'K16':42})
        self.assertTrue(all(self.d['claims'][i]==r for i,r in self.w1['claims'].items()))
        self.assertTrue(all(self.d['claims'][i]==r for i,r in self.w2['claims'].items()))
        self.assertEqual(len(set(self.pilot)|set(self.d['claims'])),302)
        self.assertEqual(sum(r['mapping']['mapping_origin']=='W23_PROPOSED' for r in self.d['claims'].values()),203)
        self.assertEqual(sum(r['mapping']['mapping_origin']=='R10_PILOT_EXACT' for r in self.d['claims'].values()),20)
    def test_frozen_records_edges_bindings_and_closure(self):
        d=self.d;owned={c.ref(r) for p in self.packs if p['owner'] in d['owners'] for r in p['records']}
        self.assertTrue(owned<=set(d['records']))
        self.assertTrue(all(self.rec[i]==r for i,r in d['records'].items()))
        self.assertEqual(d['edges'],[e for e in self.edges if e['from'] in owned or e['to'] in owned])
        self.assertEqual(d['bindings'],[b for b in self.bindings if b['view'] in owned or b['claim'] in d['claims']])
        self.assertEqual(d['required_edges'],[e for e in self.edges if e['type']=='requires' and e['from'] in d['required_closure']])
        self.assertEqual(d['closure_support_edges'],[e for e in self.edges if e['type']=='supported_by' and e['from'] in d['required_closure']])
        for i,row in d['claims'].items():
            self.assertEqual(len(row['case_view_refs']),4)
            self.assertEqual(row['requires'],sorted(e['to'] for e in self.edges if e['type']=='requires' and e['from']==i))
            self.assertEqual(set(row['case_binding_ids']),{b['id'] for b in self.bindings if b['view'] in row['case_view_refs']})
            for r in row['source_refs']:self.assertEqual(d['records'][r]['rights'],'UNKNOWN_NO_IMPORT')
            for r in row['case_view_refs']:self.assertEqual(d['records'][r]['evidenceKind'],'SYNTHETIC_EXPECTED_NOT_OBSERVED')
            m=row['mapping']
            if m['mapping_origin']=='R10_PILOT_EXACT':
                for k in ('semantic','scope','annotation'):self.assertEqual(m[k],self.pilot[i][k])
            elif m['mapping_origin']=='W23_PROPOSED':
                source=self.rec[i];ctx=self.rec[row['context_ref']]
                for k,v in [('statement',source['statement']),('limits',source['limits']),('condition',ctx['condition'])]:
                    self.assertEqual(c.restore(m['source_views'][k]),v)
    def test_all_new_target_contracts(self):
        count=0;conditions=0
        for i,row in self.d['claims'].items():
            m=row['mapping']
            if m['mapping_origin']!='W23_PROPOSED':continue
            self.assertTrue(m['candidate_inputs'] and m['split_proposal'])
            self.assertEqual(m['candidate_proxies'],[]);self.assertIsNone(m['symbolic_operation'])
            all_cond={x['kind']:x for x in m['conditions']};conditions+=len(all_cond)
            self.assertEqual(len(all_cond),len(m['conditions']))
            covered=set()
            for n,spec in m['target_variants'].items():
                actual,r=self.selected(i,n);count+=1;covered.update(actual)
                self.assertEqual(set(actual),set(spec['required_conditions']))
                self.assertTrue(all(x['state']=='UNKNOWN' for x in r['conditions']))
                for x in r['conditions']:
                    self.assertEqual(n in x['required_for'],x['required'])
                    self.assertEqual(x['selected_state'],'REQUIRED_UNKNOWN' if x['required'] else 'NOT_REQUIRED_FOR_SELECTED_TARGET')
                if spec['kind']=='SOURCE':self.assertTrue(set(actual.values())<= {'DOMAIN_SCOPE','SOURCE_PROVENANCE','REPRESENTATION_OR_NUMERIC_PREMISE'})
                if spec['kind']=='VERIFY':self.assertIn('INDEPENDENT_REFERENCE',actual.values())
                if spec['kind']=='PREMISE':self.assertIn('REPRESENTATION_OR_NUMERIC_PREMISE',actual.values())
                if spec['kind']!='AUTHORITY':self.assertFalse({'AUTHORITY','AUTHORITY_SCOPE'}&set(actual.values()))
            self.assertEqual(covered,set(all_cond))
        self.assertEqual(count,731)
        self.assertGreater(conditions,1600)
    def test_w1_five_external_dependencies_now_mapped_not_satisfied(self):
        expected={'K11-CL-AM13@1','K11-CL-AM43@1','K12-CL-TO24@1','K12-CL-TO40@1','K15-CL-GV02@1'}
        self.assertEqual({i for i,v in self.w1['external_required_mappings'].items() if v=='UNMIGRATED_REQUIRED'},expected)
        self.assertTrue(expected<=set(self.d['claims']))
        self.assertFalse(expected&set(self.d['external_required_mappings']))
        self.assertTrue(all(self.d['required_closure'][i]['mapping']['mapping_origin']=='W23_PROPOSED' for i in expected))
        self.assertEqual(sum(v=='UNMIGRATED_REQUIRED' for v in self.d['external_required_mappings'].values()),10)
        for terms in (['translation'],['music_generation'],['governance'],['workflow']):
            q=c.query(self.d,terms,'my');self.assertEqual(q['acceptedClaims'],0)
            self.assertFalse(q['dispatch_authorized']);self.assertFalse(q['context_verified'])
            self.assertNotIn('APPLICABLE',q['dependency_states'].values())
    def test_source_specific_target_requirements(self):
        rows=[
          ('K12-CL-TO24@1','invalidation',{'exact_dependency_graph','changed_source_identity','transitive_dependents'},{'unchanged_input_and_semantic_conditions'}),
          ('K12-CL-TO40@1','documented_control',{'model_card','exact_checkpoint','source_locator'},{'actual_lyrics_control_test','current_interface_test'}),
          ('K12-CL-TO40@1','required_lyrics_control',{'exact_checkpoint','language','singing_task','actual_lyrics_control_test','required_input_support','current_interface_test'},{'model_card'}),
          ('K11-CL-AM13@1','required_song_control',{'actual_lyric_recognition_and_alignment','protected_melody_reference','accompaniment_control','duration_match','current_interface_test'},{'model_card_and_paper_scope'}),
          ('K11-CL-AM43@1','actual_song_controls',{'actual_lyric_and_melody_control','independent_accompaniment_output','local_edit_protection','current_tool_interface_test','current_use_scope_evidence'},{'documented_modalities_and_controls'}),
          ('K15-CL-GV02@1','delegation',{'current_delegation_evidence','exact_subject_project_operator_audience'},{'project_edit_permission','publication_permission'}),
          ('K12-CL-TO37@1','smpte_clock',{'smpte_frame_code','ticks_per_frame','drop_frame_rate'},{'ppq','tempo_segments'}),
          ('K10-CL-EV28@1','pitch_accuracy',{'reference_voiced_denominator','absolute_frequency_candidate','pitch_tolerance','binary_voicing_no_interpolation','metric_version'},{'total_valid_frames'}),
          ('K10-CL-EV36@1','weighted_accuracy',{'positive_valid_duration','excluded_unknown_mask','coverage_denominator'},{'descending_fifth_option'}),
          ('K10-CL-EV36@1','version_policy',{'metric_version','descending_fifth_option','source_locator'},{'independent_label_reference'}),
          ('K11-CL-AM58@1','gaussian_metric',{'declared_squared_distance','compatible_embedding_space','covariance_estimation','scalar_gaussian_illustration','paper_version'},{'independent_listening_evidence'}),
          ('K15-CL-GV38@1','face_to_face_related_rights',{'jurisdiction','law_version','face_to_face_teaching_scope','published_teaching_material_exclusion','normal_exploitation_and_legitimate_interests'},{'scientific_research_copy_scope'}),
          ('K15-CL-GV38@1','research_related_rights',{'scientific_research_copy_scope','jurisdiction','normal_exploitation_and_legitimate_interests'},{'face_to_face_teaching_scope'}),
          ('K11-CL-AM50@1','mixture_consistency',{'same_timebase_channels','sum_of_estimates'},{'clean_target_reference'}),
          ('K11-CL-AM50@1','actual_source_accuracy',{'clean_target_reference','cross_source_leakage_and_attenuation'},{'sum_of_estimates'}),
          ('K12-CL-TO17@1','business_validation',{'artifact_contract','request_identity'},{'rpc_envelope'}),
          ('K11-CL-AM25@1','weight_budget',{'positive_parameter_count','bytes_per_parameter','declared_byte_unit'},{'measured_peak_memory'}),
          ('K10-CL-EV39@1','text_error',{'declared_token_unit','edit_costs','positive_reference_length'},{'lossy_export_permission','protected_relations_voice_time_pitch'}),
        ]
        for ref,variant,positive,negative in rows:
            with self.subTest(ref=ref,variant=variant):
                actual,r=self.selected(ref,variant);self.assertTrue(positive<=set(actual));self.assertFalse(negative&set(actual))
    def test_all_use_contracts_and_specific_permissions(self):
        registry=tc.authority_registry(bm.HERE/'w23-authority.tsv')
        self.assertEqual(len(registry),58)
        for (i,n),spec in registry.items():
            req,r=self.selected(i,n)
            self.assertEqual({k for k,v in req.items() if v=='AUTHORITY'},set(spec['permissions'])|set(spec['shared_constraints']))
            self.assertEqual({k for k,v in req.items() if v=='AUTHORITY_SCOPE'},set(tc.AUTH_SCOPE))
            self.assertEqual(r['requested_use'],n)
        examples=[
            ('K15-CL-GV02@1','publish',{'publication_permission','current_release_license'},{'mix_acceptance_permission'}),
            ('K15-CL-GV41@1','local_inference',{'local_voice_inference_permission'},{'remote_upload_permission','voice_training_permission','voice_publication_permission'}),
            ('K15-CL-GV43@1','train_r1',{'r1_training_permission','annotation_training_permission'},{'r2_research_permission'}),
            ('K12-CL-TO42@1','upload',{'cloud_upload_permission'},{'local_processing_permission'}),
        ]
        for i,n,positive,negative in examples:
            req,_=self.selected(i,n);self.assertTrue(positive<=set(req));self.assertFalse(negative&set(req))
    def test_professional_retrieval_and_language_scope(self):
        cases=[
          (['music_generation','singing_synthesis'],{'K11-CL-AM13@1','K11-CL-AM43@1','K12-CL-TO40@1'},{'K10-CL-EV39@1','K16-CL-MU34@1'}),
          (['finetuning','resource_budget'],{'K11-CL-AM22@1'},{'K11-CL-AM25@1','K15-CL-GV43@1'}),
          (['copyright','licensing'],{'K15-CL-GV15@1','K15-CL-GV38@1'},{'K10-CL-EV28@1','K11-CL-AM58@1'}),
          (['audio_plugin','real_time'],{'K12-CL-TO05@1','K12-CL-TO32@1','K12-CL-TO33@1'},{'K15-CL-GV38@1'}),
          (['segmentation','benchmark'],{'K10-CL-EV15@1','K10-CL-EV42@1'},{'K11-CL-AM22@1'}),
          (['asr'],{'K10-CL-EV44@1'},{'K13-CL-LA10@1','K11-CL-AM13@1','K12-CL-TO40@1'}),
        ]
        for lang in c.LANGS:
            for concepts,positive,negative in cases:
                q=c.query(self.d,concepts,lang)
                self.assertTrue(positive<=set(q['matched_roots']));self.assertFalse(negative&set(q['matched_roots']))
                self.assertEqual(q['acceptedClaims'],0);self.assertFalse(q['dispatch_authorized'])
        q=c.query(self.d,['lexical_tone'],'zh','MYANMAR_SPEECH')
        self.assertEqual(q['root_states']['K13-CL-LA02@1'],'NOT_APPLICABLE')
    def test_cumulative_registered_concept_matrix(self):
        used={v for row in self.d['claims'].values() for v in c.concepts(row['mapping'])}
        self.assertTrue(used<=set(self.d['concept_registry']))
        count=0
        for language in c.LANGS:
            for context in sorted(c.CONTEXTS):
                for concept in sorted(used):
                    q=c.query(self.d,[concept],language,context)
                    self.assertTrue(q['matched_roots'])
                    self.assertFalse(q['dispatch_authorized']);self.assertFalse(q['rights_authorized'])
                    self.assertEqual(q['acceptedClaims'],0)
                    self.assertTrue(all(q['root_states'][i]=='INSUFFICIENT_EVIDENCE' for i in q['review_roots']))
                    count+=1
        self.assertEqual(count,len(used)*len(c.LANGS)*len(c.CONTEXTS))
        self.assertGreater(count,2500)
    def test_deterministic_build(self):
        self.assertEqual(c.digest(self.d),c.digest(c.build(additional_owners=OWNERS)))
    def test_actual_batch_build_negative_fixtures(self):
        # Use a separate synthetic mapping directory with the real files copied;
        # never mutate the accepted source or active registry.
        originals={name:(bm.HERE/name).read_text() for name in ('w23-concepts.tsv','w23-authority.tsv','w23-mappings.tsv','w23-scope-notes.tsv')}
        changes=[
          ('K12-CL-TO42@1','local_process=AUTHORITY:A.local_processing_permission','local_process=AUTHORITY:A.cloud_upload_permission','authority use/permission mismatch'),
          ('K15-CL-GV41@1','train=AUTHORITY:A.voice_training_permission','train=AUTHORITY:A.remote_upload_permission','authority use/permission mismatch'),
          ('K11-CL-AM13@1','documented_control=SOURCE:S.exact_model_revision,S.modality,R.model_card_and_paper_scope','documented_control=SOURCE:V.actual_lyric_recognition_and_alignment','source conflates'),
          ('K10-CL-EV39@1','text_error=PREMISE:P.declared_token_unit,P.edit_costs,P.positive_reference_length','text_error=PREMISE:P.declared_token_unit,A.lossy_export_permission','ordinary target authority leak'),
          ('K11-CL-AM22@1','finetuning,machine_learning,resource_budget','unknown_concept,machine_learning,resource_budget','unregistered concept'),
          ('K12-CL-TO40@1','V.actual_lyrics_control_test,V.required_input_support,V.current_interface_test','P.actual_lyrics_control_test,P.required_input_support,P.current_interface_test','verification requires independent evidence'),
        ]
        for ref,old,new,error in changes:
            with self.subTest(ref=ref,error=error),tempfile.TemporaryDirectory() as td:
                p=pathlib.Path(td)
                for name,data in originals.items():
                    if name=='w23-mappings.tsv':
                        lines=data.splitlines();matches=[n for n,l in enumerate(lines) if l.startswith(ref+'|')]
                        self.assertEqual(len(matches),1);n=matches[0];self.assertIn(old,lines[n]);lines[n]=lines[n].replace(old,new);data='\n'.join(lines)+'\n'
                    (p/name).write_text(data)
                with self.assertRaisesRegex(ValueError,error):bm.read(p)
if __name__=='__main__':unittest.main()
