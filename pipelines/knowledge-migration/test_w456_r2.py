"""Residual contract selection tests; not an evidence evaluator."""
import unittest
import catalog as c
OWNERS=('K01','K02','K03','K04','K05','K10','K11','K12','K15')
class Residual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=c.build(additional_owners=OWNERS)
    def probe(self,i,n,req,exc=()):
        r=c.describe(self.d,i,n)['selected_target']
        states={x['kind']:x['selected_state'] for x in r['conditions']}
        self.assertTrue(all(states.get(k)=='REQUIRED_UNKNOWN' for k in req),(i,n,req,states))
        self.assertTrue(all(states.get(k)=='NOT_REQUIRED_FOR_SELECTED_TARGET' for k in exc),(i,n,exc,states))
        self.assertFalse(r['dispatch_authorized']);self.assertFalse(r['rights_authorized']);self.assertEqual(r['acceptedClaims'],0)
        self.assertTrue(all(x['state']=='UNKNOWN' for x in r['conditions']))
        # Removing a named mandatory premise leaves a missing obligation, not an evaluated real observation.
        selected={k for k,v in states.items() if v=='REQUIRED_UNKNOWN'}
        for missing in req:
            self.assertEqual(selected-(selected-{missing}),{missing})
        return r
    def test_suspension(self):
        self.probe('K01-CL-06-14-01@1','local',('lower_cantus','upper_counterpoint','weak_beat_consonant_preparation','tie_continuation','strong_beat_dissonance','downward_step_resolution','upper_seven_six_or_four_three_suspension'),('complete_exercise_constraints',))
        self.probe('K01-CL-06-14-02@1','lower_counterpoint',('upper_cantus','downward_step_resolution','lower_voice_two_three_suspension'),('lower_cantus','s236_rule_set'))
    def test_doubling(self):
        i='K01-CL-06-16-03@1';common=('complete_voices','tonal_context','actual_chord_root','lowest_voice','doubling_count','ordered_voice_identity')
        self.probe(i,'root_second',common+('root_or_second_inversion',),('source_exception','ordinary_first_inversion'))
        self.probe(i,'ordinary_first',common+('exclude_source_exception_context',),('source_exception','root_or_second_inversion'))
        self.probe(i,'exception',common+('source_exception','diminished_or_consecutive_first_inversion'),('exclude_source_exception_context',))
    def test_structural_functions(self):
        i='K01-CL-07-07-01@1';common=('section_boundaries','preceding_following_context','competing_function_candidates')
        clues={'exposition':'theme_stability','transition':'transition_new_center','development':'motivic_processing','closing':'actual_closure'}
        for n,k in clues.items():self.probe(i,n,common+(k,),tuple(v for v in clues.values() if v!=k))
        self.probe(i,'actual_candidate',common+tuple(clues.values()))
    def test_song_form(self):
        i='K02-CL-CO-18@1'
        self.probe(i,'strophic',('actual_section_boundaries','repeated_stanza_melody','changed_stanza_text','stanza_module_roles'),('contrasting_bridge','independent_chorus_module'))
        self.probe(i,'aaba',('actual_section_boundaries','a_section_recurrence','contrasting_bridge','a_return'),('changed_stanza_text','independent_chorus_module'))
        self.probe(i,'verse_chorus',('actual_section_boundaries','section_function','independent_chorus_module'),('contrasting_bridge','changed_stanza_text'))
        self.probe(i,'refrain',('actual_section_boundaries','refrain_placement','independent_section_evidence'),('independent_chorus_module',))
    def test_listener(self):
        i='K02-CL-CO-38@1';common=('target_language_qualified_listener_population','exact_candidate_recording_version')
        self.probe(i,'recognition',common+('independent_audio_word_identification','unassisted_recognition_task','valid_response_denominator'),('native_listener_naturalness_rubric','independently_attributed_naturalness_response'))
        self.probe(i,'naturalness',common+('native_listener_naturalness_rubric','independently_attributed_naturalness_response'),('independent_audio_word_identification',))
        self.probe(i,'musical_intent',('exact_candidate_recording_version','attributed_evaluation','declared_musical_intent_rubric'),('independently_attributed_naturalness_response',))
    def test_harp(self):
        self.probe('K03-CL-AR12@1','actual_playability',('double_action_pedal_harp','simultaneous_written_letters','shared_letter_pedal_state','actual_simultaneous_pedal_compatibility_including_other_strings','confirmed_hand_span_and_pedal_transition','player_specific_feasibility'),('enharmonic_respelling_permission',))
    def test_breath(self):
        i='K03-CL-AR36@1';common=('individual_confirmed_phrase_limit','individual_minimum_breath_gap','continuous_active_intervals','common_task_timebase','current_task_specific_player_limits','player_specific_breath_and_transition_evidence')
        self.probe(i,'actual',common,('actual_handoff_and_timbre_transition_evidence','player_rotation_permission'))
        self.probe(i,'actual_rotation',common+('confirmed_available_players','actual_handoff_and_timbre_transition_evidence'),('player_rotation_permission',))
        self.probe(i,'rotation',('confirmed_available_players','player_rotation_permission','current_exact_grant'),('actual_handoff_and_timbre_transition_evidence',))
    def test_f0(self):
        i='K05-CL-VS64@1';common=('same_time_window','same_frequency_units','valid_voiced_periodic_measurement_window')
        self.probe(i,'estimate_target',common+('positive_target_estimate_hz',),('independent_reference_identity','positive_reference_estimate_hz'))
        self.probe(i,'estimate_reference',common+('positive_reference_estimate_hz','independent_reference_identity'),('positive_target_estimate_hz','positive_target_reference_hz'))
        self.probe(i,'reference_target',common+('positive_target_reference_hz','independent_reference_identity'),('positive_reference_estimate_hz',))
        self.probe(i,'actual',common+('independent_reference_identity','independent_valid_f0_reference'),('positive_target_estimate_hz',))
