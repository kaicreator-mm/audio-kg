"""Scoped R2 regressions against the actual cumulative catalog.
No audio, legal determination, permission or numerical evaluator is implemented.
"""
import copy,json,pathlib,tempfile,unittest
from unittest.mock import patch
import catalog as c
import batch_mappings as bm
import target_contracts as tc
OWNERS=('K10','K11','K12','K15')
class R2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=c.build(additional_owners=OWNERS)
        cls.pilot=json.loads((c.ROOT/'pipelines/music-analysis/knowledge-consumption-overlay.json').read_text())['claims']
    def selected(self,i,n,required=(),excluded=()):
        r=c.describe(self.d,i,n)['selected_target']
        cond={x['kind']:x for x in r['conditions']}
        for k in required:
            self.assertEqual(cond[k]['selected_state'],'REQUIRED_UNKNOWN',(i,n,k))
        for k in excluded:
            self.assertEqual(cond[k]['selected_state'],'NOT_REQUIRED_FOR_SELECTED_TARGET',(i,n,k))
        self.assertFalse(r['dispatch_authorized']);self.assertFalse(r['rights_authorized'])
        self.assertEqual(r['acceptedClaims'],0);self.assertEqual(r['status'],'REVIEW_ONLY_UNVERIFIED')
        return r,cond
    def test_aligned_metric_premises(self):
        # Incorrect grid or sign interpretation cannot be omitted from these
        # selected metrics; no caller-supplied values can satisfy them.
        for n in ('pitch_accuracy','overall_accuracy','actual_reference'):
            self.selected('K10-CL-EV28@1',n,('common_grid','declared_negative_f0_convention'))
        for n in ('absolute_match','chroma_match','actual_reference'):
            self.selected('K10-CL-EV29@1',n,('common_frame_grid','paired_frame_identity'))
        for n in ('pitch_metrics','voicing_metrics','overall','actual_reference'):
            self.selected('K10-CL-EV30@1',n,('common_grid','paired_frame_identity','binary_voicing_zero_no_candidate'))
        self.selected('K10-CL-EV28@1','pitch_accuracy',('reference_voiced_denominator',),('total_valid_frames',))
    def test_reconstruction_host_and_control(self):
        self.selected('K11-CL-AM05@1','reconstruction',('fixed_decoder','same_reference_clock_channels','paired_output_vector_indices','declared_reference_vector','squared_error_rule'),('independent_listening_reference',))
        self.selected('K11-CL-AM05@1','index_budget',('positive_sample_rate_stride',),('same_reference_clock_channels',))
        self.selected('K12-CL-TO04@1','actual_host_qualification',('format_match','architecture_match','host_plugin_version','port_bus_rate_test'))
        self.selected('K12-CL-TO13@1','required_control',('model_revision','language','singing_task','current_interface_test','required_input_support','actual_lyrics_and_control_test'))
        self.selected('K12-CL-TO13@1','documented_card',('model_revision','model_card'),('current_interface_test','actual_lyrics_and_control_test'))
    def test_smpte_mutually_exclusive_format_targets(self):
        for i,base,suffix in [('K12-CL-TO37@1','smpte_clock','clock'),('K12-CL-TO49@1','smpte_mapping','mapping')]:
            for f,n in [(0,'smpte_format0_'+suffix),(1,base),(2,'smpte_format2_'+suffix)]:
                req={'smpte_division','drop_frame_rate','ticks_per_frame','smf_format'+str(f)}
                req|={0:{'single_track_delta_accumulation'},1:{'per_track_delta_accumulation','shared_time_axis'},2:{'per_track_delta_accumulation','independent_pattern_identity','no_automatic_merge'}}[f]
                excluded={'smf_format'+str(x) for x in (0,1,2) if x!=f}
                if f==2:excluded.add('shared_time_axis')
                if f==1:excluded.add('no_automatic_merge')
                r,_=self.selected(i,n,req,excluded)
                note=r['target_contract']['scope_and_interpretation_note']
                self.assertIn('30000/1001',note)
                self.assertIn('format '+str(f),note.lower())
            # Arithmetic of the frozen -29 illustrative premise, not parser execution.
            from fractions import Fraction
            self.assertEqual(Fraction(1200,1)/(Fraction(30000,1001)*40),Fraction(1001,1000))
            self.assertNotEqual(Fraction(1200,29*40),Fraction(1001,1000))
    def test_historical_law_distinct_from_current_case(self):
        legal={'GV13':('cover_work',),'GV26':('rights_objects','publish'),'GV37':('transfer','term_assessment'),'GV38':('personal_copy','teaching_copy','research_related_rights','face_to_face_related_rights')}
        for short,variants in legal.items():
            i='K15-CL-'+short+'@1'
            self.selected(i,'law_scope',('law_version','jurisdiction','article_locator'),('current_applicable_law','case_specific_legal_applicability'))
            for n in variants:
                _,cond=self.selected(i,n,('current_applicable_law','case_specific_legal_applicability','law_version','jurisdiction'),('article_locator',))
                self.assertEqual(cond['current_applicable_law']['category'],'INDEPENDENT_REFERENCE')
        self.selected('K15-CL-GV38@1','face_to_face_related_rights',('published_teaching_material_exclusion','normal_exploitation_and_legitimate_interests'),('scientific_research_copy_scope',))
        self.selected('K15-CL-GV38@1','research_related_rights',('scientific_research_copy_scope','normal_exploitation_and_legitimate_interests'),('face_to_face_teaching_scope','published_teaching_material_exclusion'))
    def test_cc_creation_sharing_and_exception_are_distinct(self):
        i='K15-CL-GV15@1'
        current=('current_applicable_law','case_specific_legal_applicability','cc_license_version')
        self.selected(i,'historical_nd_sharing_boundary',('assumed_no_other_permission_or_exception','legal_code'),current[:2]+('separate_adaptation_sharing_permission',))
        self.selected(i,'make_adaptation',current+('noncommercial_use','valid_license_for_material','adaptation_identity','adaptation_creation_permission'),('attribution_and_license_notice','modification_notice_if_applicable','original_sharing_permission','separate_adaptation_sharing_permission'))
        self.selected(i,'share_original',current+('noncommercial_use','unadapted_material_identity','valid_license_for_material','attribution_and_license_notice','modification_notice_if_applicable','original_sharing_permission'),('adaptation_creation_permission','separate_adaptation_sharing_permission'))
        self.selected(i,'share_adaptation',current+('adaptation_identity','separate_sharing_permission_scope','separate_adaptation_sharing_permission','noncommercial_use','attribution_and_license_notice','modification_notice_if_applicable'),('original_sharing_permission','applicable_sharing_exception'))
        self.selected(i,'share_adaptation_exception',current+('applicable_sharing_exception','adaptation_identity'),('separate_adaptation_sharing_permission','original_sharing_permission'))
    def test_exact_use_scope_and_revocation(self):
        i='K15-CL-GV41@1'
        permission={'local_inference':'local_voice_inference_permission','upload':'remote_upload_permission','train':'voice_training_permission','publish':'voice_publication_permission'}
        scope=('current_exact_grant','delegation_evidence','reference_and_audience_scope','project_subject_operator_binding','use_territory_and_time','current_grant_not_withdrawn')
        for n,p in permission.items():
            r,cond=self.selected(i,n,scope+(p,)+tuple(tc.AUTH_SCOPE),set(permission.values())-{p})
            self.assertTrue(all(cond[k]['category']=='INDEPENDENT_REFERENCE' for k in scope))
            self.assertEqual(r['requested_use'],n)
        self.selected('K15-CL-GV42@1','continued_release',('current_contract_law_review','prior_lawful_release'),('current_new_use_permission',))
        self.selected('K15-CL-GV42@1','new_use',('current_new_use_permission',),('prior_lawful_release',))
    def test_cross_wave_and_pilot_target_collision_actual_build(self):
        # Actual compiler build consumes modified temporary TSV, not a mock
        # returned catalog. No frozen file is altered.
        w1=c.build()
        targets=[w1['claims']['K13-CL-LA01@1']['mapping']['verification_target'],
                 self.pilot['K01-CL-02-04-01@1']['semantic']['goal_contract']['verification_target']]
        original=bm.read
        files=('w23-concepts.tsv','w23-authority.tsv','w23-mappings.tsv','w23-scope-notes.tsv')
        for target in targets:
            with self.subTest(target=target),tempfile.TemporaryDirectory() as td:
                root=pathlib.Path(td)
                for filename in files:
                    s=(bm.HERE/filename).read_text()
                    if filename=='w23-mappings.tsv':
                        rows=s.splitlines()
                        for k,line in enumerate(rows):
                            if line.startswith('K10-CL-EV01@1|'):
                                parts=line.split('|');parts[4]=target;rows[k]='|'.join(parts)
                        s='\n'.join(rows)+'\n'
                    (root/filename).write_text(s)
                with patch.object(bm,'read',side_effect=lambda _root,owners:original(root,owners)):
                    with self.assertRaisesRegex(ValueError,'duplicate cumulative verification target'):c.build(additional_owners=OWNERS)
        # Local variant names remain claim-qualified, e.g. source_provenance.
        self.assertEqual(c.describe(self.d,'K10-CL-EV01@1','source_provenance')['claim_ref'],'K10-CL-EV01@1')
        self.assertEqual(c.describe(self.d,'K13-CL-LA01@1','source_provenance')['claim_ref'],'K13-CL-LA01@1')
if __name__=='__main__':unittest.main()
