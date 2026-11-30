"""Six reviewer findings: explicit structural obligations, no real-world predicates."""
import unittest
import catalog as c

FULL=tuple('K%02d'%n for n in range(1,20) if n not in (13,16))
class W710R2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.d=c.build(additional_owners=FULL)
    def probe(self,i,n,required,excluded=()):
        result=c.describe(self.d,i+'@1',n)['selected_target']
        states={x['kind']:x['selected_state'] for x in result['conditions']}
        for k in required:self.assertEqual(states.get(k),'REQUIRED_UNKNOWN',(i,n,k))
        for k in excluded:self.assertEqual(states.get(k),'NOT_REQUIRED_FOR_SELECTED_TARGET',(i,n,k))
        self.assertTrue(all(x['state']=='UNKNOWN' for x in result['conditions']))
        self.assertEqual(result['acceptedClaims'],0)
        self.assertFalse(result['dispatch_authorized']);self.assertFalse(result['rights_authorized'])
        return result
    def test_p1_01_urgent_independent(self):
        for i,ordinary,measurement in [('K07-CL-AC25','actual','complete_calibrated_level_weighting_duration_record'),('K07-CL-AC49','dose','complete_calibrated_weighted_level_time_record')]:
            self.probe(i,'urgent_stop',['sudden_hearing_loss_report'],[measurement])
            self.probe(i,ordinary,[measurement],['sudden_hearing_loss_report'])
    def test_p1_02_learning_lineage_exposure(self):
        # A new ID alone, exposure unknown, changed learner/difficulty/aid state
        # cannot eliminate the corresponding required UNKNOWN obligation.
        i='K06-CL-VT53'
        shared=['same_learner_lineage','matched_task_difficulty','declared_task_goal','exposure_and_practice_history','retained_original_baseline_and_regression']
        self.probe(i,'retention',shared+['aid_removed','predeclared_delay','independent_delayed_result'],['independent_aided_result','genuinely_novel_content_and_known_unexposed_status'])
        self.probe(i,'transfer',shared+['aid_removed','genuinely_novel_content_and_known_unexposed_status','predeclared_transfer_timing','independent_transfer_result'],['independent_aided_result','independent_delayed_result'])
        self.probe(i,'aided',shared+['declared_aid_state','independent_aided_result'],['aid_removed','independent_transfer_result','independent_delayed_result'])
        for i,n,extra in [('K14-CL-ED15','transfer',['difficulty_match','comparable_task_goal_and_distinct_content']),('K14-CL-ED23','transfer',['material_exposure_and_difficulty_control','distinct_new_task_content']),('K14-CL-ED47','actual',['task_content_equivalence','exposure_history','difficulty_match','distinct_new_task_content','exact_task_and_learner_binding'])]:
            self.probe(i,n,['same_anonymous_learner_identity','known_unexposed_content_and_answer_history','declared_assistance_state']+extra)
        self.probe('K14-CL-ED15','retention',['same_anonymous_learner_identity','difficulty_match','exposure_and_practice_history','declared_assistance_state'],['known_unexposed_content_and_answer_history','independent_transfer_result'])
        self.probe('K14-CL-ED23','retention',['same_anonymous_learner_identity','difficulty_match','declared_assistance_state','exact_original_content_binding','exposure_review_and_prompt_history'],['distinct_new_task_content','independent_transfer_result'])
    def test_p1_03_retake_not_original(self):
        i='K08-CL-DA47'
        orig=['independent_original_reference','same_event_time_alignment','original_recording_chain_and_range','clipping_mask','declared_interpolation_model']
        retake=['independent_retake_comparison','distinct_new_performance_and_version','comparable_task_and_recording_conditions']
        self.probe(i,'actual',orig+['exact_recording_identity','estimated_regions_label'],retake)
        self.probe(i,'retake',retake+['exact_recording_identity','estimated_regions_label'],orig)
        self.probe(i,'estimate',['clipping_mask','available_neighbors','declared_interpolation_model'],['independent_original_reference','independent_retake_comparison'])
    def test_p1_04_research_safeguards(self):
        i='K17-CL-MC30'
        shared=['current_exact_grant','current_qualified_ethics_approval','independent_informed_consent_or_qualified_applicable_waiver','exact_approved_purpose_minimization_and_data_handling','independent_data_protection_and_authorized_scope']
        safety='independent_listening_safety_or_verified_no_listening_exposure'
        permissions={'human':'human_participant_research_permission','record':'research_recording_permission','reuse':'research_data_reuse_permission','imaging':'human_imaging_research_permission'}
        for n,p in permissions.items():
            self.probe(i,n,shared+[p]+([safety] if n!='reuse' else []),list(set(permissions.values())-{p})+([safety] if n=='reuse' else []))
        self.probe(i,'proposal',['proposed_protocol_only','no_actual_participant_or_recording'],shared+[safety]+list(permissions.values()))
    def test_p1_05_exact_grant_objects(self):
        cases=[
          ('K18-CL-SD24','use',['exact_source_hash_and_sample_rate','preset_version','grant_binds_exact_sample_and_permitted_use'],'independent_media_and_mapping_readback'),
          ('K18-CL-SD32','edit',['exact_old_new_graph','protected_edges','grant_binds_exact_versions_and_allowed_edges'],'independent_output_and_graph_diff'),
          ('K18-CL-SD44','edit',['exact_baseline_and_candidate','allowed_filter_modulation_fields','protected_notes_media_timing_other_parameters','grant_binds_exact_versions_and_allowed_fields'],'independent_patch_diff_and_new_render_review'),
          ('K19-CL-LS21','edit',['exact_saved_scene_and_actual_state_baseline','allowed_parameter_fields','protected_monitor_route_system_processing','grant_binds_exact_scene_state_and_allowed_fields'],'independent_scene_diff_and_current_readback'),
          ('K19-CL-LS39','edit',['exact_baseline_and_candidate','allowed_parameter_scope','protected_layout_monitor_rights','grant_binds_exact_revision_and_allowed_fields'],'independent_affected_metric_retest')]
        for i,n,req,technical in cases:self.probe(i,n,['current_exact_grant']+req,[technical])
    def test_p1_06_audience_actual_and_independent_stops(self):
        i='K19-CL-LS34'
        shared=['current_population_and_applicable_policy','independent_reference_position_and_occupied_interval','independent_valid_calibration','independent_continuous_rolling_15min_laeq_result','independent_applicable_peak_criterion','independent_peak_result','current_qualified_site_authority']
        stops={'stop_route':'unknown_population_or_policy','stop_reference':'missing_audience_reference_position','stop_occupancy':'unknown_occupied_interval','stop_calibration':'missing_valid_calibration','stop_window':'missing_continuous_rolling_15min_laeq_result','stop_peak_condition':'missing_applicable_peak_condition','stop_peak_result':'missing_peak_result','stop_child_policy':'missing_applicable_child_policy_when_child_targeted','stop_site':'unknown_qualified_site_authority'}
        self.probe(i,'actual',shared+['current_general_audience_policy'],['current_child_targeted_more_conservative_policy']+list(stops.values()))
        self.probe(i,'actual_child',shared+['current_child_targeted_more_conservative_policy'],['current_general_audience_policy']+list(stops.values()))
        for n,k in stops.items():self.probe(i,n,[k],shared+[v for v in stops.values() if v!=k])
        self.probe(i,'general',['who_2022_general_audience_scope'],shared)
        self.probe(i,'child',['who_2022_f1_5_3_scope'],shared)
if __name__=='__main__':unittest.main()
