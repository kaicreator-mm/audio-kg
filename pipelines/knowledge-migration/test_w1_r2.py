"""Concrete W1-review counterexamples and target obligations.
Expectations below are authored from the frozen statements and reviewer findings,
not derived from the implementation's concept/variant table.
"""
import copy,json,pathlib,tempfile,unittest
import catalog as c
import target_contracts as tc
class R2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.d=c.build()
    def ref(self,short):return ('K13-CL-' if short.startswith('LA') else 'K16-CL-')+short+'@1'
    def selected(self,short,variant):
        r=c.describe(self.d,self.ref(short),variant)['selected_target']
        self.assertEqual(r['status'],'REVIEW_ONLY_UNVERIFIED')
        self.assertFalse(r['dispatch_authorized']);self.assertFalse(r['rights_authorized']);self.assertEqual(r['acceptedClaims'],0)
        self.assertTrue(all(x['selected_state']==('REQUIRED_UNKNOWN' if x['required'] else 'NOT_REQUIRED_FOR_SELECTED_TARGET') for x in r['conditions']))
        return r,{x['kind']:x['category'] for x in r['conditions'] if x['required']}
    def test_critical_target_condition_matrix(self):
        # Each positive/negative expectation is explicitly named, not computed
        # from the table under test.
        cases=[
          ('LA01','encoding_representation',{'canonical_equivalence','logical_order'},{'lexical_identity','dictionary_version'}),
          ('LA01','lexical_lookup',{'lexical_identity','dictionary_version','language'},{'canonical_equivalence'}),
          ('LA04','comprehension_translation',{'semantic_review','hard_constraint_comparison'},{'singability_review','melody_duration_fit','five_dimension_preference','rewrite_permission'}),
          ('LA04','singable_adaptation',{'semantic_review','singability_review','melody_duration_fit'},{'rewrite_permission'}),
          ('LA04','soft_preference',{'hard_constraint_comparison','five_dimension_preference'},{'rewrite_permission'}),
          ('LA04','new_creation',{'rewrite_permission'},{'singability_review'}),
          ('LA05','beat_duration',{'timebase_match','positive_tempo','positive_note_durations'},{'native_review','phonetic_duration_constraint'}),
          ('LA05','syllable_note_grouping',{'rest_and_melisma_mapping','syllable_definition'},{'native_review'}),
          ('LA05','pronunciation_duration_risk',{'native_review','phonetic_duration_constraint'},{'source_locator'}),
          ('LA07','historical_numbering',{'source_locator','source_quality','historical_author'},{'tone_label_equivalence','native_review','candidate_syllable_duration'}),
          ('LA07','modern_tone_equivalence',{'tone_label_equivalence','native_review','dialect'},{'source_locator'}),
          ('LA07','score_record',{'candidate_syllable_duration','dialect'},{'native_review'}),
          ('LA09','hard_constraint_rejection',{'meaning_polarity','hard_constraint_match'},{'listener_preference','adaptation_permission'}),
          ('LA09','soft_preference',{'hard_constraint_match','listener_preference'},{'adaptation_permission'}),
          ('LA12','reported_experiment',{'source_locator','study_id'},{'cue_interaction','label_equivalence'}),
          ('LA12','response_count',{'listener_response_denominator'},{'cue_interaction','label_equivalence'}),
          ('LA14','semantic_hard_gate',{'semantic_field_match'},{'rhythm_fit','native_review','new_creation_permission'}),
          ('LA14','rhythm_and_pronunciation',{'rhythm_fit','native_review'},{'new_creation_permission'}),
          ('LA15','rhyme_jaccard',{'nonempty_union'},{'positive_comparable_denominators','semantic_review_separate','syllable_unit'}),
          ('LA15','syllable_distance',{'positive_comparable_denominators','syllable_unit','nonnegative_syllable_counts'},{'nonempty_union','semantic_review_separate'}),
          ('LA15','meaning_review',{'semantic_review_separate'},{'nonempty_union','positive_comparable_denominators'}),
          ('LA17','historical_accompaniment_report',{'source_locator'},{'native_pronunciation_review','accompaniment_identity'}),
          ('LA17','singer_pronunciation',{'native_pronunciation_review'},{'source_locator'}),
          ('MU09','published_debate',{'source_locator','study_scope'},{'actual_fieldwork_date','participant_statement'}),
          ('MU09','actual_fieldwork_date',{'actual_fieldwork_date'},{'participant_statement','source_locator'}),
          ('MU23','reported_tuning_example',{'source_locator','performer','repertoire'},{'actual_reference_and_tolerance'}),
          ('MU23','actual_frequency_mapping',{'actual_reference_and_tolerance','performer','repertoire'},{'source_locator'}),
          ('MU34','study_sample_report',{'source_locator','sampling_unit'},{'denominator_validity','missingness'}),
          ('MU34','sample_denominator',{'denominator_validity'},{'missingness','source_locator'}),
          ('MU37','historical_media',{'source_locator','period'},{'current_distribution_reference'}),
          ('MU37','current_distribution',{'current_distribution_reference'},{'dated_media_evidence','period','source_locator'}),
        ]
        for ref,variant,required,excluded in cases:
            with self.subTest(ref=ref,variant=variant):
                _,actual=self.selected(ref,variant)
                self.assertTrue(required<=set(actual),(required-set(actual)))
                self.assertFalse(excluded&set(actual),excluded&set(actual))
        self.assertEqual(len(cases),31)
    def test_categories_not_evidence_substitution(self):
        for ref,variant,kind,category in [
          ('LA01','encoding_representation','canonical_equivalence','REPRESENTATION_OR_NUMERIC_PREMISE'),
          ('LA05','beat_duration','timebase_match','REPRESENTATION_OR_NUMERIC_PREMISE'),
          ('LA12','response_count','listener_response_denominator','REPRESENTATION_OR_NUMERIC_PREMISE'),
          ('LA15','rhyme_jaccard','nonempty_union','REPRESENTATION_OR_NUMERIC_PREMISE'),
          ('LA15','syllable_distance','positive_comparable_denominators','REPRESENTATION_OR_NUMERIC_PREMISE'),
          ('MU34','sample_denominator','denominator_validity','REPRESENTATION_OR_NUMERIC_PREMISE'),
          ('LA04','new_creation','rewrite_permission','TASK_INTENT'),
          ('MU09','published_debate','source_locator','SOURCE_PROVENANCE'),
          ('MU09','actual_fieldwork_date','actual_fieldwork_date','INDEPENDENT_REFERENCE'),
          ('MU23','actual_frequency_mapping','actual_reference_and_tolerance','INDEPENDENT_REFERENCE')]:
            _,actual=self.selected(ref,variant);self.assertEqual(actual[kind],category)
        for row in self.d['claims'].values():
            m=row['mapping']
            if m['mapping_origin']!='W1_PROPOSED':continue
            for x in m['conditions']:
                if x['category']=='REPRESENTATION_OR_NUMERIC_PREMISE':
                    self.assertIn(x['premise_kind'],('NUMERIC','NORMATIVE','REPRESENTATION'))
                    self.assertTrue(x['premise_definition'])
                if x['category']=='SOURCE_PROVENANCE':
                    self.assertEqual(x['evidence_boundary'],'CITED_RECORD_SCOPE_ONLY_NOT_INDEPENDENT_OBSERVATION')
    def test_use_specific_authority(self):
        permitted={'listen':'listening_access','record':'recording_consent','reproduce':'reproduction_permission','train':'training_permission'}
        for use,permission in permitted.items():
            r,conds=self.selected('MU25',use)
            self.assertEqual(r['requested_use'],use)
            self.assertEqual({k for k,v in conds.items() if v=='AUTHORITY'},{permission})
            self.assertEqual({k for k,v in conds.items() if v=='AUTHORITY_SCOPE'},set(tc.AUTH_SCOPE))
            self.assertFalse(set(permitted.values())-{permission}&set(conds))
        _,scope=self.selected('MU25','event_description')
        self.assertFalse(set(permitted.values())&set(scope))
        for ref,variant,condition in [('MU05','reuse_work','reuse_permission'),('MU26','internal_research','research_permission'),('MU41','publish','publication_permission'),('MU42','restricted_access','authorized_researcher_access')]:
            _,conds=self.selected(ref,variant);self.assertEqual({k for k,v in conds.items() if v=='AUTHORITY'},{condition})
    def test_all_new_variants_unknown_and_complete(self):
        count=0
        for row in self.d['claims'].values():
            m=row['mapping']
            if m['mapping_origin']!='W1_PROPOSED':continue
            seen=set()
            for name,spec in m['target_variants'].items():
                r=tc.evaluate(m,name);count+=1
                actual={x['kind'] for x in r['conditions'] if x['required']};seen.update(actual)
                self.assertEqual(actual,set(spec['required_conditions']))
                self.assertTrue(all(x['state']=='UNKNOWN' for x in r['conditions']))
                self.assertFalse(r['rights_authorized']);self.assertFalse(r['dispatch_authorized']);self.assertEqual(r['acceptedClaims'],0)
                if spec['kind']=='SOURCE':self.assertFalse(any(x['category']=='INDEPENDENT_REFERENCE' and x['required'] for x in r['conditions']))
                if spec['kind']!='AUTHORITY':self.assertFalse(any(x['category'] in ('AUTHORITY','AUTHORITY_SCOPE') and x['required'] for x in r['conditions']))
                for condition in m['conditions']:self.assertEqual(name in condition['required_for'],condition['kind'] in actual)
            self.assertEqual(seen,{x['kind'] for x in m['conditions']})
        self.assertGreater(count,160)
        with self.assertRaisesRegex(ValueError,'unknown target variant'):self.selected('LA15','bogus')
        with self.assertRaisesRegex(ValueError,'pilot uses'):c.describe(self.d,self.ref('LA02'),'source_provenance')
    def test_professional_concept_expectations(self):
        # ASR is a registered concept with no W1 roots. MusicGen/DiffSinger
        # coverage is generation/synthesis, not recognition or ethnographic sampling.
        expect={
          'asr':set(),
          'music_generation':{'LA10','LA20'},
          'singing_synthesis':{'LA10','LA20'},
          'model_evaluation':{'LA10','LA20'},
          'ethnographic_study':{'MU34'},
          'population_sampling':{'MU12','MU17','MU34'},
        }
        for term,refs in expect.items():
            for lang in c.LANGS:
                q=c.query(self.d,[term],lang,'SPECIFIC_STUDY')
                self.assertEqual(set(q['matched_roots']),{self.ref(x) for x in refs})
        for terms,required,excluded in [
            (['history','lexical_tone'],{'LA07','LA17'},{'LA10','LA20','MU34'}),
            (['adaptation','alignment'],{'LA14','LA16'},{'LA10','LA20','MU34'}),
            (['model_evaluation','ethnography'],set(),{'MU34','LA10','LA20'}),
            (['model_evaluation','population_sampling'],set(),{'MU34','LA10','LA20'})]:
            q=c.query(self.d,terms,'my','MYANMAR_HISTORICAL')
            self.assertTrue({self.ref(x) for x in required}<=set(q['matched_roots']))
            self.assertFalse({self.ref(x) for x in excluded}&set(q['matched_roots']))
        with self.assertRaises(ValueError):c.query(self.d,['bogus_concept'],'my')
    def test_four_malformed_actual_builds(self):
        lines=(c.HERE/'w1-mappings.tsv').read_text().splitlines()
        for col,value in [(4,'first_target,second_target'),(10,'NONE'),(7,'script,canonical_equivalence'),(3,'bogus_concept')]:
            changed=list(lines);row=changed[1].split('|');row[col]=value;changed[1]='|'.join(row)
            with tempfile.TemporaryDirectory() as td:
                p=pathlib.Path(td)/'bad.tsv';p.write_text('\n'.join(changed)+'\n')
                with self.assertRaises(ValueError):c.build(mappings_path=p)
    def test_condition_contract_rejects_missing_or_misplaced(self):
        with self.assertRaisesRegex(ValueError,'cross-category'):tc.contract('K13-CL-LA01@1',['script'],['script'],[],{'a':('VERIFY',['script'])})
        with self.assertRaisesRegex(ValueError,'conflates'):tc.contract('X',['language'],['native_review'],[],{'a':('SOURCE',['native_review','language'])})
        with self.assertRaisesRegex(ValueError,'uncovered'):tc.contract('X',['language'],['native_review'],[],{'a':('PREMISE',['language'])})
        with self.assertRaisesRegex(ValueError,'permission/intent'):tc.contract('X',['language'],[],['training_permission'],{'a':('VERIFY',['language','training_permission'])})
if __name__=='__main__':unittest.main()
