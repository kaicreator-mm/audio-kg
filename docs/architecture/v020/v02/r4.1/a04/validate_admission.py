"""A04 L1 evaluation admission contract validation, fail-closed, not runtime authority.

Validates EVALUATION-ADMISSION.json against the frozen, blob-pinned inputs
(r4.1 A01 inventory, r4.1 frontier lanes, r4.1 F01 selection, r4.2 task DAG,
twelve r4/ family method/result pins), the #407/7592656384 numeric gate
proposals, and the focused two-P1 repair contract #407/7596673269:
P1-01 every gate is compared as a full semantic object (metric/op/value plus
unit/stat/scope/semantics/measure, exact field set) against this frozen
reviewed contract -- never against candidate-derived data;
P1-02 family reference roles, structured control identities with roles, and
per-unit six-fixture applicability are frozen exactly; truth leakage,
empty/missing/duplicate controls, clean/adverse role changes and applicability
corruption fail closed.
Exit 0 only for the complete contract; every mutation in the legacy 48-control
suite and the focused suite must be rejected. No network, stdlib only, no audio.
"""
import copy, hashlib, json, sys
from pathlib import Path

R41 = "docs/architecture/v020/v02/r4.1/"
R42 = "docs/architecture/v020/v02/r4.2/"
R4 = "docs/architecture/v020/v02/r4/"
INPUT_KEYS = {"inventory_blob", "frontier_blob", "f01_selection_blob", "dag_blob"}
FAMILY_FILES = {  # family -> (method file, result file)
    "B01": ("NOTE-CENTER-DEV-METHOD.md", "NOTE-CENTER-DEV-ACTUAL-RESULT.json"),
    "B02": ("PHASE-ENVELOPE-DEV-METHOD.md", "PHASE-ENVELOPE-DEV-ACTUAL-RESULT.json"),
    "B03": ("EXPANDED-TIMING-BASELINE-DEV-METHOD.md", "EXPANDED-TIMING-BASELINE-DEV-ACTUAL-RESULT.json"),
    "C01": ("VOCAL-PRODUCTION-DEV-METHOD.md", "VOCAL-PRODUCTION-DEV-ACTUAL-RESULT.json"),
    "C02": ("AUDIO-REPAIR-DEV-METHOD.md", "AUDIO-REPAIR-DEV-ACTUAL-RESULT.json"),
    "C03": ("DRY-RESTORE-DEV-METHOD.md", "DRY-RESTORE-DEV-ACTUAL-RESULT.json"),
}
PINS12 = {  # family -> (method blob, result blob) as recorded in #407/7588929577
    "B01": ("1f99e9d3521b557d714e81af164b7b165442d29e", "60dacd78b0ab7200c62e92db92a9d7f9a27c6e3b"),
    "B02": ("e7a05ee2c929b508226fa4fe780623d39d0ed4ce", "b80a87f71c84564dfdac72229db03e36e96d48ac"),
    "B03": ("4024b3d3face7c85a4af6895c5cb0fded80df6c1", "2b2df3790b3caf8b20ef32b9ba9cb011175d001e"),
    "C01": ("fb959c4503ca5b12922b46b9300a950f6488061f", "5d99d9757ed7b3e77914bb2246583bbe4227f2ca"),
    "C02": ("022fe89afd1ea793c67745cbe78f4ba2e93bbf5a", "eaba9a1f2e782c771b663e4d06e71f192d3ebcc0"),
    "C03": ("b53b9ae79589af357c634c8265bdd94e7b62b68d", "15f2ef48cc6f0b52f2de47679520a9ecc272e26f"),
}
_AUTH = {"execution_tier": "L1_POLICY", "source_rights": "NONE_NEW", "real_audio_access": False,
         "pjs_dev_read": False, "pjs_heldout": "CLOSED", "B5": "CLOSED", "runtime_authority": False,
         "training": False, "model_acquisition": False, "data_acquisition": False, "gpu": False,
         "provider": False, "publication": False, "production": False, "r5_activation": False,
         "L2_admission": "NOT_CLAIMED", "L3_admission": "NOT_CLAIMED", "listening_executed": False,
         "synthetic_fixtures": "DETERMINISTIC_PREDECLARED_DESCRIPTION_ONLY"}
_BUDGET = {"cpu_threads_max": 2, "memory_mib_max": 1024, "gpu_bytes": 0, "clip_seconds_max": 30,
           "seconds_per_clip_max": 120}
_LANE_CAPS = {"F06": {"seconds_per_clip_max": 30, "clip_seconds_max": 30},
              "F07": {"seconds_per_clip_max": 60, "clip_seconds_max": 15},
              "F09": {"seconds_per_clip_max": 120, "clip_seconds_max": 5},
              "F10": {"seconds_per_clip_max": 60, "clip_seconds_max": 30}}
_F01_COND = {"F06": ("F06-M01", "music-context target inference"),
             "F07": ("F07-M01", "pitch-shift restoration research"),
             "F09": ("F09-M01", "mask-conditioned spectral inpainting"),
             "F10": ("F10-M01", "Restore-Separate-Restore")}
_F01_DEFER = {"F08", "F11"}
_FAMILY_LISTEN = {"B01": True, "B02": True, "B03": True, "C01": True, "C02": False, "C03": True}
_PLAN = {"total": 6, "clean_no_change": 2, "adverse_boundary": 2}
_CLEAN_ROLE = {"CLEAN_NO_CHANGE"}
_ADVERSE_ROLE = {"ADVERSE_BOUNDARY", "NEGATIVE_CONTROL", "HISTORICAL_REPLAY"}


def g(metric, op, value, **kw):
    """One full gate object of the frozen reviewed semantic contract (P1-01)."""
    d = {"metric": metric, "op": op, "value": value}
    d.update(kw)
    return d


_GATES = {  # unit -> exact full gate objects; list order and field sets are contract
    "vocal.pitch.shift": [
        g("known_requested_shift_median_abs_error", "<=", 15, stat="median", unit="cents"),
        g("known_requested_shift_p95_abs_error", "<=", 35, stat="p95", unit="cents"),
        g("duration_and_outside_support", "==", "EXACT")],
    "vocal.pitch.correct": [
        g("explicit_target_median_abs_error", "<=", 12, stat="median", unit="cents"),
        g("natural_target_selection_correct_match", ">=", 80, stat="rate", unit="percent",
          scope="independent_note_events_within_50c_note_tolerance"),
        g("correct_note_negatives_unnecessary_intervention", "<=", 5, stat="rate", unit="percent"),
        g("ambiguous_cases", "==", "ABSTAIN")],
    "vocal.pitch.expression": [
        g("centered_contour_rmse_delta_vs_before", "<=", 0.5, stat="rmse", unit="cents",
          scope="fixed_control_and_real_paired_observations"),
        g("protected_consonant_voicing_failures", "==", "REPORTED"),
        g("vibrato_glide_synthetic_historical_rmse", "<=", 15, stat="rmse", unit="cents",
          scope="historical_retained")],
    "vocal.formant.control": [
        g("relative_formant_displacement_error", "<=", 10, stat="median", unit="percent",
          scope="known_resonator_or_reference"),
        g("unrequested_f0_median_shift", "<=", 15, stat="median", unit="cents", semantics="MUST_NOT_EXCEED")],
    "vocal.timbre.restore": [
        g("neutral_warp_residual", "<=", 3, unit="dB", scope="bounded"),
        g("paired_restoration_benefit_vs_bypass", ">=", 10, stat="reduction", unit="percent",
          scope="prespecified_envelope_or_formant_error_independently_measurable"),
        g("material_loss_vs_X41", "==", "NONE"),
        g("labels", "==", "INDEPENDENT_FORMANT_PHONEME_IDENTITY_AND_LISTENING"),
        g("distinct_change", "==", "HARMONIC_DRIVEN_SIGNAL_CHANGE_REQUIRED")],
    "vocal.timing.edit": [
        g("requested_output_event_median_error", "<=", 20, stat="median", unit="ms"),
        g("requested_output_event_p95_error", "<=", 50, stat="p95", unit="ms"),
        g("duration_outside_and_clock_mapping", "==", "EXACT"),
        g("mapped_f0_median_error", "<=", 25, stat="median", unit="cents")],
    "vocal.timing.transient": [
        g("protected_onset_consonant_displacement", "<=", 20, stat="median", unit="ms",
          scope="relative_intended_map"),
        g("audible_junction", "==", "NO_SEVERE"),
        g("duration", "==", "EXACT"),
        g("output_event_labels", "==", "ACTUAL_INDEPENDENT_REQUIRED")],
    "vocal.eq.parametric": [
        g("target_response_max_error", "<=", 1, stat="max", unit="dB", scope="predeclared_supported_sweep"),
        g("gain_stability", "==", "STABLE_BOUNDED")],
    "vocal.eq.dynamic": [
        g("active_band_gain_target_error", "<=", 1, stat="measured", unit="dB"),
        g("attack_release_time_error", "<=", 20, stat="measured", unit="percent",
          scope="specified_time_on_calibrated_steps"),
        g("inactive_band_unintended_change", "<=", 0.5, unit="dB")],
    "vocal.dynamics.compress": [
        g("settled_gain_error", "<=", 1, unit="dB"),
        g("envelope_time_error", "<=", 20, unit="percent", scope="target"),
        g("transients", "==", "PROTECTED")],
    "vocal.dynamics.deess": [
        g("event_precision", ">=", 0.8, stat="independent", unit="ratio"),
        g("event_recall", ">=", 0.8, stat="independent", unit="ratio"),
        g("non_sibilant_attenuation", "<=", 1, unit="dB")],
    "audio.limit.truepeak": [
        g("truepeak_measurement_error", "<=", 0.1, stat="independent_4x_oversampled", measure="OUTPUT_DBTP",
          unit="dB", scope="requested_ceiling_plus_0.1db_not_sample_peak_not_meter_discrepancy"),
        g("over_ceiling_intervention", "==", "POSITIVE_ACTUAL"),
        g("sub_ceiling", "==", "IDENTITY"),
        g("latency", "==", "DOCUMENTED")],
    "vocal.deplosive": [
        g("event_precision", ">=", 0.8, stat="independent", unit="ratio"),
        g("event_recall", ">=", 0.8, stat="independent", unit="ratio"),
        g("unaffected_low_frequency_consonant_region_loss", "<=", 1, unit="dB")],
    "vocal.breath.control": [
        g("event_precision", ">=", 0.8, stat="independent", unit="ratio"),
        g("event_recall", ">=", 0.8, stat="independent", unit="ratio"),
        g("prescribed_breath_gain_error", "<=", 1, unit="dB"),
        g("intentional_breath_phoneme_false_edit", "<=", 5, stat="negatives", unit="percent")],
    "audio.defect.detect": [
        g("per_defect_event_precision", ">=", 0.8, stat="independent", unit="ratio"),
        g("per_defect_event_recall", ">=", 0.8, stat="independent", unit="ratio"),
        g("clean_false_positive", "<=", 5, stat="event_opportunities", unit="percent")],
    "audio.denoise": [
        g("clean_paired_error_energy_improvement_over_degraded", ">=", 3, stat="independent", unit="dB"),
        g("music_target_preservation", "==", "SCORED_SEPARATELY"),
        g("strata", "==", "STATIONARY_AND_NONSTATIONARY_SEPARATE")],
    "audio.declip": [
        g("affected_mse_reduction", ">=", 20, stat="known_injection", unit="percent"),
        g("outside_local_mask", "==", "EXACT_UNTOUCHED_WHEN_LOCAL_MASK_SUPPLIED")],
    "audio.declick": [
        g("affected_mse_reduction", ">=", 80, stat="known_short_clicks", unit="percent"),
        g("outside_local_support", "==", "EXACT"),
        g("transient_negatives", "==", "PRESERVED")],
    "audio.spectral.repair": [
        g("masked_region_error_energy_improvement_vs_degraded", ">=", 3, unit="dB",
          scope="declared_clean_scoring_truth"),
        g("observed_bin_consistency", "==", "RESIDUAL_REPORTED"),
        g("outside_authorized_support", "==", "EXACT_WITHIN_DECLARED_RECONSTRUCTION_TOLERANCE")],
    "vocal.dereverb": [
        g("paired_dry_wet_si_sdr_improvement_over_unchanged_wet", ">=", 1, stat="independent", unit="dB",
          scope="mismatched_or_unknown_room"),
        g("vocal_harm_vs_mature_comparator", "==", "NO_MATERIAL")],
    "vocal.bleed.remove": [
        g("independent_bleed_attenuation", ">=", 3, unit="dB"),
        g("target_energy_loss_in_protected_support", "<=", 1, unit="dB",
          scope="paired_actual_target_non_target_truth")],
    "vocal.stem.restore": [
        g("paired_si_sdr_over_frozen_separation_only", ">=", 1, unit="dB"),
        g("target_harm", "==", "NO_MATERIAL"),
        g("dry_truth", "==", "INDEPENDENT_WITHHELD")],
}
_NATURAL = {"vocal.pitch.correct", "vocal.pitch.expression", "vocal.formant.control",
            "vocal.timbre.restore", "vocal.timing.edit", "vocal.timing.transient",
            "vocal.dynamics.deess", "vocal.deplosive", "vocal.breath.control",
            "audio.defect.detect", "audio.denoise", "audio.spectral.repair",
            "vocal.dereverb", "vocal.bleed.remove", "vocal.stem.restore"}
_LISTEN_UNITS = {"vocal.pitch.expression", "vocal.timbre.restore", "vocal.timing.transient",
                 "vocal.eq.dynamic", "vocal.dynamics.compress"}
_ROUTING = {"A05": 440, "A06": 441, "D03": 442, "F12": None, "F03": None, "D02": None, "E02": None, "E01": None}
_FORBIDDEN = {"no_statistical_population_generalization_claims",
              "no_pooling_event_counts_as_independent_subjects",
              "synthetic_correctness_is_not_natural_or_professional_truth",
              "exposed_same_corpus_heldout_is_not_independent_evaluation",
              "proxy_is_not_formant_identity_or_phonetic_truth",
              "nominal_clock_map_is_not_observed_output_event",
              "matched_injection_inverse_is_not_blind_restoration",
              "zero_interventions_is_not_validated_safety_limiter",
              "no_L2_or_L3_admission_claimed_from_A04",
              "no_listening_or_data_rights_inferred_from_this_policy",
              "no_repeated_same_cohort_tuning_or_proxy_qualification_of_missing_professional_references"}
_ROLES = {  # family -> exact reference roles (P1-02)
    "B01": {"route": "TARGET_CONDITIONED_AND_REFERENCE_FREE", "input": "eligible_vocal_clip",
            "reference": "independent_note_event_labels", "target": "explicit_or_inferred_note_target",
            "withheld_scoring_truth": "NONE", "evaluator": "CANDIDATE_INDEPENDENT",
            "given_reference_is_withheld_truth": False},
    "B02": {"route": "REFERENCE_CONDITIONED", "input": "shifted_or_degraded_vocal_source",
            "given_reference": "aligned_reference_not_withheld_truth",
            "withheld_scoring_truth": "independent_formant_phoneme_identity_labels",
            "blind_route": "HOLD_NOT_SELECTED", "blind_clean_access": False,
            "withheld_truth_used_as_candidate_input": False},
    "B03": {"route": "MAP_CONDITIONED", "input": "vocal_clip_with_anchor_map",
            "reference": "independent_output_event_labels",
            "nominal_clock_map": "not_observed_acoustic_event", "withheld_scoring_truth": "NONE"},
    "C01": {"route": "PARAMETER_CONDITIONED", "input": "vocal_or_program_clip",
            "reference": "independent_event_labels_or_oversampled_truepeak_meter",
            "sample_clamp": "not_true_peak", "withheld_scoring_truth": "NONE"},
    "C02": {"route": "MASK_OR_DETECTION_CONDITIONED", "input": "degraded_clip",
            "reference": "independent_per_defect_labels_and_clean_truth",
            "oracle_masks": "separate_from_estimated",
            "generated_content_is_original_truth": False, "withheld_scoring_truth": "NONE"},
    "C03": {"route": "SEPARATION_FROZEN_COMPARATOR", "input": "mixture_or_bleed_clip",
            "dry_truth": "independent_withheld", "estimated_stem_is_dry_truth": False,
            "separation_only_comparator": "frozen_same_output"},
}
_CONTROLS = {  # family -> exact structured control identities with roles (P1-02)
    "B01": [("deterministic_pitch_shift_sweep_fixtures", "ADVERSE_BOUNDARY"),
            ("vibrato_and_glide_parameterized_fixtures", "ADVERSE_BOUNDARY"),
            ("note_event_grid_fixtures_with_known_targets", "KNOWN_TARGET_POSITIVE"),
            ("same_input_bypass_pair", "CLEAN_NO_CHANGE"),
            ("identity_no_change_fixtures", "CLEAN_NO_CHANGE"),
            ("matched_renderer_reference_pair", "COMPARATOR_PAIR")],
    "B02": [("known_resonator_reference_fixtures", "KNOWN_TARGET_POSITIVE"),
            ("equal_information_X41_control", "NEGATIVE_CONTROL"),
            ("full_bin_same_solver_ablation", "COMPARATOR_PAIR"),
            ("harmonic_driven_signal_change_assertion", "ADVERSE_BOUNDARY"),
            ("formant_boundary_shift_fixtures", "ADVERSE_BOUNDARY"),
            ("same_input_bypass_pair", "CLEAN_NO_CHANGE"),
            ("identity_no_change_fixtures", "CLEAN_NO_CHANGE")],
    "B03": [("synthetic_anchor_map_fixtures_with_known_events", "KNOWN_TARGET_POSITIVE"),
            ("plus_minus_40ms_fixed_offset_placements_historical", "ADVERSE_BOUNDARY"),
            ("padding_crop_and_junction_cases", "ADVERSE_BOUNDARY"),
            ("wsola_and_atempo_comparator_pair", "COMPARATOR_PAIR"),
            ("X47_failure_replay", "HISTORICAL_REPLAY"),
            ("same_input_bypass_pair", "CLEAN_NO_CHANGE"),
            ("identity_no_change_fixtures", "CLEAN_NO_CHANGE")],
    "C01": [("predeclared_supported_sweep_fixtures", "KNOWN_TARGET_POSITIVE"),
            ("sweep_edge_cases_fixtures", "ADVERSE_BOUNDARY"),
            ("over_and_sub_ceiling_fixtures", "ADVERSE_BOUNDARY"),
            ("calibrated_gain_step_fixtures", "KNOWN_TARGET_POSITIVE"),
            ("known_sibilant_and_non_sibilant_event_fixtures", "KNOWN_TARGET_POSITIVE"),
            ("plosive_consonant_event_fixtures", "KNOWN_TARGET_POSITIVE"),
            ("breath_and_phoneme_negative_fixtures", "NEGATIVE_CONTROL"),
            ("oversampled_truepeak_meter_reference_fixtures", "COMPARATOR_PAIR"),
            ("same_input_bypass_pair", "CLEAN_NO_CHANGE"),
            ("identity_no_change_fixtures", "CLEAN_NO_CHANGE")],
    "C02": [("known_injection_matrix_9_cases_historical", "HISTORICAL_REPLAY"),
            ("deterministic_noise_clipping_and_click_fixtures", "KNOWN_TARGET_POSITIVE"),
            ("severe_degradation_boundary_fixtures", "ADVERSE_BOUNDARY"),
            ("clean_no_change_controls", "CLEAN_NO_CHANGE"),
            ("identity_no_change_fixtures", "CLEAN_NO_CHANGE"),
            ("oracle_vs_estimated_mask_ablation", "COMPARATOR_PAIR"),
            ("fixed_AR_and_spectral_interpolation_comparator_pair", "COMPARATOR_PAIR"),
            ("X44_replay", "HISTORICAL_REPLAY")],
    "C03": [("paired_dry_wet_synthetic_room_fixtures", "KNOWN_TARGET_POSITIVE"),
            ("leakage_mix_fixtures_with_known_target_and_non_target", "ADVERSE_BOUNDARY"),
            ("room_mismatch_boundary_fixtures", "ADVERSE_BOUNDARY"),
            ("frozen_separation_only_reference_output", "COMPARATOR_PAIR"),
            ("X45_matched_arithmetic_control", "NEGATIVE_CONTROL"),
            ("same_input_bypass_pair", "CLEAN_NO_CHANGE"),
            ("identity_no_change_fixtures", "CLEAN_NO_CHANGE")],
}
_APPLICABLE = {  # unit -> exact applicable family control names (P1-02)
    "vocal.pitch.shift": ["deterministic_pitch_shift_sweep_fixtures", "vibrato_and_glide_parameterized_fixtures",
                          "note_event_grid_fixtures_with_known_targets", "same_input_bypass_pair",
                          "identity_no_change_fixtures"],
    "vocal.pitch.correct": ["note_event_grid_fixtures_with_known_targets",
                            "deterministic_pitch_shift_sweep_fixtures",
                            "vibrato_and_glide_parameterized_fixtures", "same_input_bypass_pair",
                            "identity_no_change_fixtures"],
    "vocal.pitch.expression": ["vibrato_and_glide_parameterized_fixtures",
                               "deterministic_pitch_shift_sweep_fixtures",
                               "note_event_grid_fixtures_with_known_targets", "same_input_bypass_pair",
                               "identity_no_change_fixtures", "matched_renderer_reference_pair"],
    "vocal.formant.control": ["known_resonator_reference_fixtures", "formant_boundary_shift_fixtures",
                              "harmonic_driven_signal_change_assertion", "same_input_bypass_pair",
                              "identity_no_change_fixtures", "full_bin_same_solver_ablation"],
    "vocal.timbre.restore": ["known_resonator_reference_fixtures",
                             "harmonic_driven_signal_change_assertion", "formant_boundary_shift_fixtures",
                             "equal_information_X41_control", "full_bin_same_solver_ablation",
                             "same_input_bypass_pair", "identity_no_change_fixtures"],
    "vocal.timing.edit": ["synthetic_anchor_map_fixtures_with_known_events",
                          "plus_minus_40ms_fixed_offset_placements_historical",
                          "padding_crop_and_junction_cases", "wsola_and_atempo_comparator_pair",
                          "same_input_bypass_pair", "identity_no_change_fixtures"],
    "vocal.timing.transient": ["padding_crop_and_junction_cases",
                               "plus_minus_40ms_fixed_offset_placements_historical",
                               "synthetic_anchor_map_fixtures_with_known_events", "X47_failure_replay",
                               "same_input_bypass_pair", "identity_no_change_fixtures"],
    "vocal.eq.parametric": ["predeclared_supported_sweep_fixtures", "sweep_edge_cases_fixtures",
                            "over_and_sub_ceiling_fixtures", "same_input_bypass_pair",
                            "identity_no_change_fixtures"],
    "vocal.eq.dynamic": ["calibrated_gain_step_fixtures", "sweep_edge_cases_fixtures",
                         "over_and_sub_ceiling_fixtures", "same_input_bypass_pair",
                         "identity_no_change_fixtures"],
    "vocal.dynamics.compress": ["calibrated_gain_step_fixtures", "over_and_sub_ceiling_fixtures",
                                "sweep_edge_cases_fixtures", "same_input_bypass_pair",
                                "identity_no_change_fixtures"],
    "vocal.dynamics.deess": ["known_sibilant_and_non_sibilant_event_fixtures",
                             "breath_and_phoneme_negative_fixtures", "sweep_edge_cases_fixtures",
                             "same_input_bypass_pair", "identity_no_change_fixtures"],
    "audio.limit.truepeak": ["over_and_sub_ceiling_fixtures", "sweep_edge_cases_fixtures",
                             "oversampled_truepeak_meter_reference_fixtures", "same_input_bypass_pair",
                             "identity_no_change_fixtures"],
    "vocal.deplosive": ["plosive_consonant_event_fixtures", "breath_and_phoneme_negative_fixtures",
                        "sweep_edge_cases_fixtures", "same_input_bypass_pair", "identity_no_change_fixtures"],
    "vocal.breath.control": ["breath_and_phoneme_negative_fixtures", "plosive_consonant_event_fixtures",
                             "sweep_edge_cases_fixtures", "same_input_bypass_pair",
                             "identity_no_change_fixtures"],
    "audio.defect.detect": ["known_injection_matrix_9_cases_historical",
                            "severe_degradation_boundary_fixtures", "clean_no_change_controls",
                            "identity_no_change_fixtures", "X44_replay",
                            "fixed_AR_and_spectral_interpolation_comparator_pair"],
    "audio.denoise": ["known_injection_matrix_9_cases_historical",
                      "deterministic_noise_clipping_and_click_fixtures",
                      "severe_degradation_boundary_fixtures", "clean_no_change_controls",
                      "identity_no_change_fixtures", "fixed_AR_and_spectral_interpolation_comparator_pair"],
    "audio.declip": ["known_injection_matrix_9_cases_historical", "severe_degradation_boundary_fixtures",
                     "clean_no_change_controls", "identity_no_change_fixtures"],
    "audio.declick": ["known_injection_matrix_9_cases_historical", "severe_degradation_boundary_fixtures",
                      "clean_no_change_controls", "identity_no_change_fixtures"],
    "audio.spectral.repair": ["known_injection_matrix_9_cases_historical",
                              "severe_degradation_boundary_fixtures", "clean_no_change_controls",
                              "identity_no_change_fixtures", "oracle_vs_estimated_mask_ablation",
                              "fixed_AR_and_spectral_interpolation_comparator_pair"],
    "vocal.dereverb": ["paired_dry_wet_synthetic_room_fixtures",
                       "leakage_mix_fixtures_with_known_target_and_non_target",
                       "room_mismatch_boundary_fixtures", "frozen_separation_only_reference_output",
                       "same_input_bypass_pair", "identity_no_change_fixtures"],
    "vocal.bleed.remove": ["leakage_mix_fixtures_with_known_target_and_non_target",
                           "room_mismatch_boundary_fixtures", "frozen_separation_only_reference_output",
                           "X45_matched_arithmetic_control", "same_input_bypass_pair",
                           "identity_no_change_fixtures"],
    "vocal.stem.restore": ["leakage_mix_fixtures_with_known_target_and_non_target",
                           "room_mismatch_boundary_fixtures", "paired_dry_wet_synthetic_room_fixtures",
                           "frozen_separation_only_reference_output", "X45_matched_arithmetic_control",
                           "same_input_bypass_pair", "identity_no_change_fixtures"],
}
_ISOLATION = {  # family -> exact frozen independent-reference-isolation contract text (P1-02)
    "B01": "independent note-event labels and candidate-independent evaluator; blind route not claimed; "
           "X40/X41 negatives retained; discrete note classification precision never promoted to final quality",
    "B02": "F01 role contract REFERENCE_CONDITIONED with blind route HELD_NOT_SELECTED; given reference never "
           "treated as withheld truth; blind clean access false; withheld scoring truth never used as candidate "
           "input; independent formant/phoneme/identity labels scored separately from spectral-envelope "
           "proxies; spectral-envelope proxy or speaker embedding never equated to identity alone",
    "B03": "actual independent output-event labels required; nominal source-anchor clock map never treated as "
           "measured output event; multi-anchor maps and local geometry scored on observed events",
    "C01": "independent oversampled true-peak measurement and independent event labels for "
           "deess/deplosive/breath; limiter interventions counted as actual interventions; numeric "
           "step/response tolerances apply only to declared in-scope settled windows; sample clamp never "
           "presented as true peak",
    "C02": "independent per-defect labels and clean masks; oracle vs estimated masks separated; no reference "
           "leakage into candidates; actual unknown defects separately labelled and never scored as known; "
           "generated content never counted as original truth; unrepairable cases abstain, not silently "
           "replaced",
    "C03": "withheld independent dry truth never replaced by estimated stem; paired actual target/non-target "
           "truth required for bleed; all reference improvements scored on exact aligned fixed support; metric "
           "floors, zero-denominator and abstention documented; no oracle information fed into candidates; no "
           "inference of detail recovery or dereverberation from bleed results",
}
_FOCUSED = {
    "pack": "#407@7596673269", "claim_generation": 2, "claim_ref": "#407@7596915137",
    "predecessor_terminal_release": "#407@7596893071",
    "predecessor_head": "1c7cc28339d534cbeac8810aad453b82a7939042",
    "predecessor_tree": "8fffdb7b88fd9622f09cce9f66452e9c6e4af5bd",
    "p1_refs": ["#407@7596593588", "#402@7596594943"],
    "p1_01_fix": "every gate bound to its full reviewed semantic field set (metric/op/value plus "
                 "unit/stat/scope/semantics/measure where present) by exact frozen contract in the validator, "
                 "not candidate-derived; unit/stat/scope changes are threshold changes and fail closed",
    "p1_02_fix": "family reference roles, structured control identities with roles, and per-unit six-fixture "
                 "applicability frozen exactly; truth leakage, empty/missing/duplicate controls, clean/adverse "
                 "role changes and applicability corruption fail closed",
    "truepeak_semantics": "independent >=4x oversampled OUTPUT dBTP <= requested ceiling + 0.1dB; not sample "
                          "peak and not meter discrepancy",
    "new_control_identities": ["identity_no_change_fixtures", "formant_boundary_shift_fixtures",
                               "sweep_edge_cases_fixtures", "severe_degradation_boundary_fixtures",
                               "room_mismatch_boundary_fixtures", "plosive_consonant_event_fixtures"],
    "scope_note": "exact executable fixture recipes, actual runner, comparator version and signal results "
                  "deferred to separately admitted owning producer task pack; lists describe controls, not "
                  "executed audio",
}


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha1(b):
    return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()


def role_count(names, roles_of, roleset):
    return sum(1 for n in names if roles_of[n] in roleset)


def validate(a, inv_raw, fr_raw, sel_raw, dag_raw, blobs12):
    need(a["format"] == "audio-kg-r41-a04-evaluation-admission/1", "format")
    need(a["status"] == "L1_POLICY_NO_REAL_MATERIAL_VALIDATION_CONTRACT", "scope")
    need(a["base"] == "6f1ee0ba37854c50b20c6792152b3769b68ee7cc" and
         a["base_tree"] == "7e03a9a3902f155b5f7a1c27f5db9d0813256b44", "base pins")
    ps = a["pinned_standard"]
    need(ps == {"repository": "kaicreator-mm/ai-development-standard", "version": "4.19.0",
                "revision": "933c4fd3e0e1b9f1a73ed6a9b552077baaf5376c"}, "ADS pin")
    pins = a["input_pins"]
    raws = {"inventory_blob": inv_raw, "frontier_blob": fr_raw, "f01_selection_blob": sel_raw,
            "dag_blob": dag_raw}
    need(set(pins) == INPUT_KEYS, "pin keys")
    for k, raw in raws.items():
        need(pins[k] == sha1(raw), "input pin drift: " + k)
    inv, fr, sel, dag = json.loads(inv_raw), json.loads(fr_raw), json.loads(sel_raw), json.loads(dag_raw)
    need(a["native"]["task"] == "A04" and a["native"]["issue"] == 407 and
         a["native"]["parent_issue"] == 402, "native identity")
    node = next(t for t in dag["tasks"] if t["id"] == "A04")
    need(node["required_level"] == a["native"]["required_level"] == "L1_POLICY", "required level")
    need(node["native_issue"] == 407 and node["depends_on"] == ["A00"] and node["priority"] == "P0", "A04 node")
    need(a["native"]["blocked_by"] == [{"issue": 403, "state": "CLOSED"}], "blocked_by satisfied")
    need(a["authority"] == _AUTH, "authority")
    need(a["focused_repair"] == _FOCUSED, "focused repair contract")
    rec = a["admission_recovery"]
    need(rec["blocked_attempt"]["accepted_claim_consumed"] is False and
         rec["blocked_attempt"]["generation_consumed"] == 0 and
         rec["blocked_attempt"]["bypassed"] is False and
         rec["blocked_attempt"]["refs"] == ["#407@7588929577", "#402@7588934630"], "blocked attempt retained")
    need(rec["claim"]["generation"] == 1 and rec["claim"]["profile"] == "LOCAL_BUILDER" and
         rec["claim"]["claim_key"] == "kaicreator-mm/audio-kg#407:builder:__default__" and
         rec["task_pack_ref"] and rec["claim"]["ref"] and rec["owner_direction"] and
         len(rec["precedent_chain"]) == 3, "claim chain")
    m = a["material_ledger"]
    need(m["status"] == "HISTORICAL_RECEIPTS_ONLY_NO_AVAILABILITY_CLAIM" and
         m["rights_authority"] == "#376@7575165087" and m["acquisition_receipt"] == "#376@7575268672",
         "material authority")
    p = m["pjs"]
    need(p["fixed_sources"] == 12 and p["acquisition_byte_ceiling"] == 350000000 and
         p["bytes_acquired"] == 275217584 and p["bytes_retained"] == 25900713 and
         p["manifest_sha256"] == "c9ce3ea81d82bef0f7cc81154b4f10d3c37877a0d39239f649a815478eee344f" and
         p["version"] == "v1.1" and p["labels"] == "Manual Labels v2", "pjs ledger")
    d, h = m["dev_set"], m["heldout"]
    need(d["ids"] == ["001", "011", "021", "031", "041", "061", "071"] and
         d["strict_reject"] == ["051"] and d["substitution_allowed"] is False and
         d["boundary_evaluation_exposed"] is True and d["untouched_independent_test"] is False, "dev ledger")
    need(h["ids"] == ["050", "081", "091", "100"] and h["state"] == "CLOSED_TO_PROCESSING" and
         h["prior_strict_reject"] == ["091"] and h["same_corpus"] is True and
         h["untouched_independent"] is False and m["b5"] == {"fixed20": "CLOSED"}, "heldout/B5 ledger")
    need(m["physical_availability"] == "NOT_VERIFIED_NO_CLAIM" and
         "A05" in m["future_actual_use"], "no availability claim")
    gm = a["preregistration_minima"]
    need(gm["natural_reference_units"]["min_clips"] == 6 and
         gm["natural_reference_units"]["min_source_groups"] == 3 and
         gm["event_classification"]["min_positive_events"] == 20 and
         gm["event_classification"]["min_negative_events"] == 20 and
         gm["event_classification"]["same_group_minima"] is True and
         gm["continuous_processing"]["min_paired_clips_per_claimed_stratum"] == 6 and
         gm["continuous_processing"]["bypass"] == "SAME_INPUT_IMMUTABLE" and
         gm["continuous_processing"]["comparator"] == "EXACT_MATURE" and
         gm["adverse_clean_controls"]["min_distinct"] == 3 and
         gm["adverse_clean_controls"]["in_addition_to_positives"] is True, "preregistration minima")
    sf = gm["synthetic_fixtures"]
    need(sf["min_predeclared_deterministic"] == 6 and sf["min_clean_no_change"] == 2 and
         sf["min_boundary_adverse"] == 2 and sf["counts_as_independent_natural_evidence"] is False,
         "synthetic fixture minima")
    li = gm["listening"]
    need(li["min_independent_qualified_listeners"] == 3 and li["min_clips"] == 6 and
         li["protocol"] == "RANDOMIZED_BLINDED_LEVEL_MATCHED_PAIRED" and
         li["reporting"] == "CLIP_LEVEL_MEDIANS_AND_INDIVIDUAL_DISAGREEMENTS" and
         li["reject_conditions"] == ["severe_introduced_artifact", "systematic_loss_vs_mature_comparator"] and
         li["executed_by_A04"] is False, "listening gate")
    need(gm["failure_abstain_reporting"] == "ALL_FAILURES_AND_ABSTENTIONS_COUNTED_AND_REPORTED",
         "failure reporting")
    b = a["budgets"]
    need(all(b[k] == v for k, v in _BUDGET.items()) and b["lane_caps_precedence"] == _LANE_CAPS and
         len(b["record_per_run"]) >= 7 and b["mature_route_target"] == "LTE_1X_REALTIME_ON_LTE_30S_CLIPS" and
         b["research_method"] == "MAY_BE_SLOWER_WITHIN_FROZEN_CAP_NOT_PRODUCTION_QUALIFIED" and
         b["a04_disk_writes"] == "NO_NEW_DISK_OR_AUDIO_WRITES_METADATA_ONLY", "budgets")
    fam = {f["id"]: f for f in a["families"]}
    lanes = {l["id"]: l for l in fr["lanes"]}
    sel_lanes = {r["id"]: r for r in sel["lanes"]}
    need(len(a["families"]) == 6 and set(fam) == {"B01", "B02", "B03", "C01", "C02", "C03"}, "family denominator")
    inv_units = {u["id"]: u for u in inv["units"]}
    seen = []
    for fid, f in fam.items():
        lane = lanes[f["lane"]]
        need(f["required"] is True and f["lane_key"] == lane["key"] and lane["consumer"] == fid, "family lane " + fid)
        need(f["bypass"] == "SAME_INPUT_IMMUTABLE" and f["mature_baseline"]["comparator"] and
             f["mature_baseline"]["source"], "family contract " + fid)
        need(f["independent_reference_isolation"] == _ISOLATION[fid], "isolation contract " + fid)
        need(f["reference_roles"] == _ROLES[fid], "reference roles " + fid)
        cs = f["controls"]
        need(isinstance(cs, list) and len(cs) >= 5, "controls list " + fid)
        need(all(isinstance(c, dict) and set(c) == {"name", "role"} and isinstance(c["name"], str) and
                 c["name"] and isinstance(c["role"], str) for c in cs), "control rows " + fid)
        names = [c["name"] for c in cs]
        need(len(set(names)) == len(names), "duplicate control " + fid)
        roles_of = {c["name"]: c["role"] for c in cs}
        need([(c["name"], c["role"]) for c in cs] == _CONTROLS[fid], "control identities " + fid)
        need(role_count(names, roles_of, _CLEAN_ROLE) >= 2 and
             role_count(names, roles_of, _ADVERSE_ROLE) >= 2, "clean/adverse roles " + fid)
        need(f["listening"]["required"] == _FAMILY_LISTEN[fid], "family listening " + fid)
        fp = f["historical_pins"]
        mf, rf = FAMILY_FILES[fid]
        need(fp["method"]["path"] == R4 + mf and fp["result"]["path"] == R4 + rf and
             fp["receipt"] == "#407@7588929577" and fp["scope_experience"], "family pins " + fid)
        need(fp["method"]["blob"] == PINS12[fid][0] == blobs12[(fid, "method")] and
             fp["result"]["blob"] == PINS12[fid][1] == blobs12[(fid, "result")], "family pin drift " + fid)
        s = sel_lanes[f["lane"]]
        if f["lane"] in _F01_DEFER:
            need(f["f01"]["decision"] == "DEFER" and f["f01"]["selected_candidate"] is None and
                 s["selected_candidate"] is None and f["f01"]["reason"] and f["f01"]["reopen"], "f01 defer " + fid)
        else:
            mid, cand = _F01_COND[f["lane"]]
            need(f["f01"]["decision"] == "CONDITIONAL_KEY_METHOD" and
                 f["f01"]["method_id"] == mid == s["method_id"] and
                 f["f01"]["selected_candidate"] == cand == s["selected_candidate"], "f01 lineage " + fid)
        for u in f["units"]:
            uid = u["id"]
            need(uid in inv_units and inv_units[uid]["required"] is True and
                 inv_units[uid]["frontier_lane"] == lane["key"], "unit roster " + uid)
            need(u["inventory_gate"] == inv_units[uid]["gate"], "frozen gate text " + uid)
            need(u["natural_reference_required"] == (uid in _NATURAL), "natural flag " + uid)
            need(u["listening_required"] == (uid in _LISTEN_UNITS), "listening flag " + uid)
            need(u["fixture_plan"] == _PLAN, "fixture plan " + uid)
            ap = u["applicable_controls"]
            need(ap == _APPLICABLE[uid], "applicable controls " + uid)
            need(ap and len(set(ap)) == len(ap) and set(ap) <= set(names), "applicable subset " + uid)
            need(role_count(ap, roles_of, _CLEAN_ROLE) >= _PLAN["clean_no_change"] and
                 role_count(ap, roles_of, _ADVERSE_ROLE) >= _PLAN["adverse_boundary"],
                 "applicable clean/adverse minimum " + uid)
            need(u["gates"] == _GATES[uid], "gate semantic contract " + uid)
            seen.append(uid)
    need(len(seen) == 22 and len(set(seen)) == 22, "22 unit denominator")
    for fid in ("B01", "B02", "B03", "C01"):
        need(set(fam[fid]["listening"]["explicit_unit_gates"]) ==
             _LISTEN_UNITS & {u["id"] for u in fam[fid]["units"]}, fid + " explicit listening")
    need(fam["C02"]["listening"]["explicit_unit_gates"] == [] and
         fam["C03"]["listening"]["explicit_unit_gates"] == [], "C02/C03 explicit listening")
    rg = a["result_grading"]
    need(set(rg["gate_values"]) == {"PASS", "FAIL", "BLOCKED", "NOT_RUN", "NOT_APPLICABLE"} and
         rg["safety_co_primary"] is True and rg["aggregate_score_compensation"] is False and
         len(rg["outcome_separation"]) == 5 and "T5 qualified" in rg["qualification_non_promotion"],
         "result grading")
    need(set(rg["hold_semantics"]["forbidden_responses"]) ==
         {"denominator_reduction", "substitution", "silent_replacement", "fake_closure", "relaxed_threshold"} and
         all(rg["hold_semantics"][k] == "HOLD" for k in ("missing_minima", "missing_rights",
                                                         "missing_independent_reference_or_evaluator")),
         "hold semantics")
    need(set(a["forbidden_extrapolations"]) == _FORBIDDEN, "forbidden extrapolations")
    rt = a["obligation_routing"]
    need(set(rt) == set(_ROUTING) and all(rt[k]["duty"] for k in rt) and
         rt["A05"]["issue"] == 440 and rt["A06"]["issue"] == 441 and rt["D03"]["issue"] == 442 and
         "not a future D02" in rt["F12"]["duty"] and "requires this A04 policy" in rt["E01"]["duty"],
         "obligation routing")
    vc = a["validation_contract"]
    need(vc["fail_closed"] is True and vc["stdlib_only"] is True and vc["deterministic"] is True and
         vc["offline"] is True and vc["cpu_only"] is True and vc["input_blob_pins"] == 4 and
         vc["family_pins"] == 12 and vc["negative_controls_min"] >= 20 and
         vc["gate_contract"] == "FULL_SEMANTIC_FIELD_EQUALITY_VS_FROZEN_REVIEWED_CONTRACT" and
         vc["per_unit_fixture_plan"] is True and vc["family_controls_structured_with_roles"] is True and
         vc["reference_roles_frozen"] is True and vc["focused_repair_pack"] == "#407@7596673269" and
         vc["admission_effect"] == "VALIDATION_GATE_ONLY_NO_RUNTIME_AUTHORITY" and
         vc["validator"].endswith("a04/validate_admission.py"), "validation contract")
    need(len(a["experience"]) >= 8, "experience")
    return True


def negatives(a, raws, blobs12):
    inv_raw, fr_raw, sel_raw, dag_raw = raws
    ms = [  # legacy 48-control suite, preserved verbatim from the reviewed predecessor
        lambda x: x.update(format="audio-kg-r41-a04-evaluation-admission/2"),
        lambda x: x.update(base="0" * 40),
        lambda x: x["authority"].update(gpu=True),
        lambda x: x["authority"].update(real_audio_access=True),
        lambda x: x["authority"].update(L2_admission="CLAIMED"),
        lambda x: x["authority"].update(pjs_heldout="OPEN"),
        lambda x: x["authority"].update(B5="OPEN"),
        lambda x: x["authority"].update(listening_executed=True),
        lambda x: x["families"].pop(),
        lambda x: x["families"][0]["units"].pop(),
        lambda x: x["families"][0]["units"][0]["gates"][0].update(value=16),
        lambda x: x["families"][0]["units"][0]["gates"].append(
            {"metric": "extra", "op": "<=", "value": 99, "unit": "cents"}),
        lambda x: x["families"][2]["units"][0]["gates"][0].update(value=21),
        lambda x: x["families"][3]["units"][3]["gates"][0].update(value=0.79),
        lambda x: x["families"][4]["units"][0]["gates"][2].update(value=6),
        lambda x: x["families"][5]["units"][1]["gates"][0].update(value=2),
        lambda x: x["input_pins"].update(inventory_blob="0" * 40),
        lambda x: x["input_pins"].update(dag_blob="0" * 40),
        lambda x: x["families"][0]["historical_pins"]["method"].update(blob="0" * 40),
        lambda x: x["families"][5]["historical_pins"]["result"].update(blob="0" * 40),
        lambda x: x["material_ledger"]["pjs"].update(bytes_acquired=275217583),
        lambda x: x["material_ledger"]["dev_set"].update(strict_reject=[]),
        lambda x: x["material_ledger"]["heldout"].update(state="OPEN"),
        lambda x: x["material_ledger"].update(b5={"fixed20": "OPEN"}),
        lambda x: x["material_ledger"].update(physical_availability="VERIFIED_AVAILABLE"),
        lambda x: x["preregistration_minima"]["listening"].update(min_independent_qualified_listeners=2),
        lambda x: x["preregistration_minima"]["synthetic_fixtures"].update(min_predeclared_deterministic=5),
        lambda x: x["preregistration_minima"]["event_classification"].update(min_positive_events=19),
        lambda x: x["budgets"].update(cpu_threads_max=3),
        lambda x: x["budgets"].update(seconds_per_clip_max=121),
        lambda x: x["budgets"]["lane_caps_precedence"]["F07"].update(seconds_per_clip_max=61),
        lambda x: x["result_grading"].update(safety_co_primary=False),
        lambda x: x["result_grading"].update(aggregate_score_compensation=True),
        lambda x: x["result_grading"]["hold_semantics"]["forbidden_responses"].remove("substitution"),
        lambda x: x["forbidden_extrapolations"].pop(),
        lambda x: x["obligation_routing"].pop("F12"),
        lambda x: x["obligation_routing"]["A05"].update(issue=999),
        lambda x: x["admission_recovery"]["blocked_attempt"].update(bypassed=True),
        lambda x: x["admission_recovery"]["claim"].update(generation=2),
        lambda x: x["families"][0]["units"][1].update(inventory_gate="tampered"),
        lambda x: x["families"][0]["units"][1].update(natural_reference_required=False),
        lambda x: x["families"][4]["listening"].update(required=True),
        lambda x: x["families"][0]["f01"].update(selected_candidate="reference-free singing pitch correction"),
        lambda x: x["families"][3]["f01"].update(decision="CONDITIONAL_KEY_METHOD", method_id="F11-M01",
                                                 selected_candidate="x"),
        lambda x: x["families"][0]["units"].append(dict(x["families"][5]["units"][0])),
        lambda x: x["native"].update(required_level="L2_ACTUAL"),
        lambda x: x["validation_contract"].update(fail_closed=False),
        lambda x: x["experience"].pop(),
    ]
    ms += [  # focused two-P1 suite (#407/7596673269): the four named witnesses first
        lambda x: x["families"][0]["units"][0]["gates"][0].update(unit="ratio"),  # N1 pitch cents->ratio
        lambda x: x["families"][3]["units"][4]["gates"][0].update(stat="sample_peak"),  # N2 truepeak
        lambda x: x["families"][1].update(
            independent_reference_isolation="use withheld scoring truth as candidate input"),  # N3 leak
        lambda x: x["families"][0]["controls"][0].update(name=""),  # N4 empty control
        lambda x: x["families"][3]["units"][1]["gates"][0].update(tolerance="loose"),  # extra field
        lambda x: x["families"][3]["units"][2]["gates"][0].pop("unit"),  # missing field
        lambda x: x["families"][0]["units"][1]["gates"][1].update(
            scope="independent_note_events_within_40c_note_tolerance"),  # scope change
        lambda x: x["families"][1]["controls"].append(dict(x["families"][1]["controls"][0])),  # duplicate
        lambda x: x["families"][0]["controls"][3].update(role="ADVERSE_BOUNDARY"),  # role change
        lambda x: x["families"][4]["controls"].pop(3),  # missing control
        lambda x: x["families"][0]["units"][0]["fixture_plan"].update(total=5),  # count change
        lambda x: x["families"][2]["units"][0]["fixture_plan"].update(clean_no_change=1),  # count change
        lambda x: x["families"][1]["units"][1]["applicable_controls"].append("nonexistent_control"),
        lambda x: x["families"][5]["units"][0].update(applicable_controls=[]),
        lambda x: x["families"][1]["reference_roles"].update(route="BLIND"),  # role change
        lambda x: x["families"][5]["reference_roles"].update(estimated_stem_is_dry_truth=True),  # leak
        lambda x: x["families"][0].pop("reference_roles"),
        lambda x: x["families"][2].update(
            independent_reference_isolation="nominal clock map is the measured event"),  # leak
        lambda x: x["families"][3]["units"][3]["gates"][0].update(stat="nominal"),  # stat change
        lambda x: x["families"][2]["units"][0]["gates"][0].update(unit="s"),  # unit change
        lambda x: x["families"][4]["units"][0].pop("fixture_plan"),
        lambda x: x["families"][2].update(controls=[{"name": "x", "role": "CLEAN_NO_CHANGE"}]),  # corruption
        lambda x: x["focused_repair"].update(claim_generation=3),
        lambda x: x["validation_contract"].update(gate_contract="TUPLE_EQUALITY"),
        lambda x: x["families"][0]["controls"][4].update(role="KNOWN_TARGET_POSITIVE"),  # clean count drop
        lambda x: x["families"][3]["units"][4].update(applicable_controls=list(
            reversed(x["families"][3]["units"][4]["applicable_controls"]))),  # order contract
    ]
    legacy = 0
    for i, fn in enumerate(ms):
        v = copy.deepcopy(a)
        fn(v)
        try:
            validate(v, inv_raw, fr_raw, sel_raw, dag_raw, blobs12)
        except (ValueError, KeyError, TypeError):
            if i < 48:
                legacy += 1
            continue
        raise AssertionError("negative %d accepted" % i)
    return legacy, len(ms) - legacy, len(ms)


if __name__ == "__main__":
    root = Path(sys.argv[2])
    a = json.loads(Path(sys.argv[1]).read_bytes())
    blobs12 = {}
    for fid, (mf, rf) in FAMILY_FILES.items():
        blobs12[(fid, "method")] = sha1((root / R4 / mf).read_bytes())
        blobs12[(fid, "result")] = sha1((root / R4 / rf).read_bytes())
    raws = ((root / (R41 + "a01/INVENTORY.json")).read_bytes(),
            (root / (R41 + "FRONTIER-LANES.json")).read_bytes(),
            (root / (R41 + "f01/SELECTION.json")).read_bytes(),
            (root / (R42 + "TASK_DAG.json")).read_bytes())
    assert validate(a, raws[0], raws[1], raws[2], raws[3], blobs12)
    lg, fc, tot = negatives(a, raws, blobs12)
    print("A04 admission contract PASS; negative controls %d legacy + %d focused = %d rejected" % (lg, fc, tot))
