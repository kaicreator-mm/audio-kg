"""A04 L1 evaluation admission contract validation, fail-closed, not runtime authority.

Validates EVALUATION-ADMISSION.json against the frozen, blob-pinned inputs
(r4.1 A01 inventory, r4.1 frontier lanes, r4.1 F01 selection, r4.2 task DAG,
twelve r4/ family method/result pins) and the #407/7592656384 numeric gate
proposals. Exit 0 only for the complete contract; every mutation in the
negative suite must be rejected. No network, no stdlib dependency, no audio.
"""
import copy, hashlib, json, sys
from pathlib import Path

R41 = "docs/architecture/v020/v02/r4.1/"
R42 = "docs/architecture/v020/v02/r4.2/"
R4 = "docs/architecture/v020/v02/r4/"
INPUTS = {  # relative to repo root -> admission["input_pins"] key
    R41 + "a01/INVENTORY.json": "inventory_blob",
    R41 + "FRONTIER-LANES.json": "frontier_blob",
    R41 + "f01/SELECTION.json": "f01_selection_blob",
    R42 + "TASK_DAG.json": "dag_blob",
}
FAMILY_FILES = {  # family -> (method file, result file)
    "B01": ("NOTE-CENTER-DEV-METHOD.md", "NOTE-CENTER-DEV-ACTUAL-RESULT.json"),
    "B02": ("PHASE-ENVELOPE-DEV-METHOD.md", "PHASE-ENVELOPE-DEV-ACTUAL-RESULT.json"),
    "B03": ("EXPANDED-TIMING-BASELINE-DEV-METHOD.md", "EXPANDED-TIMING-BASELINE-DEV-ACTUAL-RESULT.json"),
    "C01": ("VOCAL-PRODUCTION-DEV-METHOD.md", "VOCAL-PRODUCTION-DEV-ACTUAL-RESULT.json"),
    "C02": ("AUDIO-REPAIR-DEV-METHOD.md", "AUDIO-REPAIR-DEV-ACTUAL-RESULT.json"),
    "C03": ("DRY-RESTORE-DEV-METHOD.md", "DRY-RESTORE-DEV-ACTUAL-RESULT.json"),
}
PINS12 = {  # family -> {"method": blob, "result": blob} as recorded in #407/7588929577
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
_GATES = {  # unit -> exact [(metric, op, value), ...] from #407/7592656384
    "vocal.pitch.shift": [("known_requested_shift_median_abs_error", "<=", 15),
                          ("known_requested_shift_p95_abs_error", "<=", 35),
                          ("duration_and_outside_support", "==", "EXACT")],
    "vocal.pitch.correct": [("explicit_target_median_abs_error", "<=", 12),
                            ("natural_target_selection_correct_match", ">=", 80),
                            ("correct_note_negatives_unnecessary_intervention", "<=", 5),
                            ("ambiguous_cases", "==", "ABSTAIN")],
    "vocal.pitch.expression": [("centered_contour_rmse_delta_vs_before", "<=", 0.5),
                               ("protected_consonant_voicing_failures", "==", "REPORTED"),
                               ("vibrato_glide_synthetic_historical_rmse", "<=", 15)],
    "vocal.formant.control": [("relative_formant_displacement_error", "<=", 10),
                              ("unrequested_f0_median_shift", "<=", 15)],
    "vocal.timbre.restore": [("neutral_warp_residual", "<=", 3),
                             ("paired_restoration_benefit_vs_bypass", ">=", 10),
                             ("material_loss_vs_X41", "==", "NONE"),
                             ("labels", "==", "INDEPENDENT_FORMANT_PHONEME_IDENTITY_AND_LISTENING"),
                             ("distinct_change", "==", "HARMONIC_DRIVEN_SIGNAL_CHANGE_REQUIRED")],
    "vocal.timing.edit": [("requested_output_event_median_error", "<=", 20),
                          ("requested_output_event_p95_error", "<=", 50),
                          ("duration_outside_and_clock_mapping", "==", "EXACT"),
                          ("mapped_f0_median_error", "<=", 25)],
    "vocal.timing.transient": [("protected_onset_consonant_displacement", "<=", 20),
                               ("audible_junction", "==", "NO_SEVERE"),
                               ("duration", "==", "EXACT"),
                               ("output_event_labels", "==", "ACTUAL_INDEPENDENT_REQUIRED")],
    "vocal.eq.parametric": [("target_response_max_error", "<=", 1),
                            ("gain_stability", "==", "STABLE_BOUNDED")],
    "vocal.eq.dynamic": [("active_band_gain_target_error", "<=", 1),
                         ("attack_release_time_error", "<=", 20),
                         ("inactive_band_unintended_change", "<=", 0.5)],
    "vocal.dynamics.compress": [("settled_gain_error", "<=", 1),
                                ("envelope_time_error", "<=", 20),
                                ("transients", "==", "PROTECTED")],
    "vocal.dynamics.deess": [("event_precision", ">=", 0.8), ("event_recall", ">=", 0.8),
                             ("non_sibilant_attenuation", "<=", 1)],
    "audio.limit.truepeak": [("truepeak_measurement_error", "<=", 0.1),
                             ("over_ceiling_intervention", "==", "POSITIVE_ACTUAL"),
                             ("sub_ceiling", "==", "IDENTITY"), ("latency", "==", "DOCUMENTED")],
    "vocal.deplosive": [("event_precision", ">=", 0.8), ("event_recall", ">=", 0.8),
                        ("unaffected_low_frequency_consonant_region_loss", "<=", 1)],
    "vocal.breath.control": [("event_precision", ">=", 0.8), ("event_recall", ">=", 0.8),
                             ("prescribed_breath_gain_error", "<=", 1),
                             ("intentional_breath_phoneme_false_edit", "<=", 5)],
    "audio.defect.detect": [("per_defect_event_precision", ">=", 0.8),
                            ("per_defect_event_recall", ">=", 0.8),
                            ("clean_false_positive", "<=", 5)],
    "audio.denoise": [("clean_paired_error_energy_improvement_over_degraded", ">=", 3),
                      ("music_target_preservation", "==", "SCORED_SEPARATELY"),
                      ("strata", "==", "STATIONARY_AND_NONSTATIONARY_SEPARATE")],
    "audio.declip": [("affected_mse_reduction", ">=", 20),
                     ("outside_local_mask", "==", "EXACT_UNTOUCHED_WHEN_LOCAL_MASK_SUPPLIED")],
    "audio.declick": [("affected_mse_reduction", ">=", 80),
                      ("outside_local_support", "==", "EXACT"),
                      ("transient_negatives", "==", "PRESERVED")],
    "audio.spectral.repair": [("masked_region_error_energy_improvement_vs_degraded", ">=", 3),
                              ("observed_bin_consistency", "==", "RESIDUAL_REPORTED"),
                              ("outside_authorized_support", "==", "EXACT_WITHIN_DECLARED_RECONSTRUCTION_TOLERANCE")],
    "vocal.dereverb": [("paired_dry_wet_si_sdr_improvement_over_unchanged_wet", ">=", 1),
                       ("vocal_harm_vs_mature_comparator", "==", "NO_MATERIAL")],
    "vocal.bleed.remove": [("independent_bleed_attenuation", ">=", 3),
                           ("target_energy_loss_in_protected_support", "<=", 1)],
    "vocal.stem.restore": [("paired_si_sdr_over_frozen_separation_only", ">=", 1),
                           ("target_harm", "==", "NO_MATERIAL"),
                           ("dry_truth", "==", "INDEPENDENT_WITHHELD")],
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


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha1(b):
    return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()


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
    need(set(pins) == set(raws), "pin keys")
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
    g = a["preregistration_minima"]
    need(g["natural_reference_units"]["min_clips"] == 6 and
         g["natural_reference_units"]["min_source_groups"] == 3 and
         g["event_classification"]["min_positive_events"] == 20 and
         g["event_classification"]["min_negative_events"] == 20 and
         g["event_classification"]["same_group_minima"] is True and
         g["continuous_processing"]["min_paired_clips_per_claimed_stratum"] == 6 and
         g["continuous_processing"]["bypass"] == "SAME_INPUT_IMMUTABLE" and
         g["continuous_processing"]["comparator"] == "EXACT_MATURE" and
         g["adverse_clean_controls"]["min_distinct"] == 3 and
         g["adverse_clean_controls"]["in_addition_to_positives"] is True, "preregistration minima")
    sf = g["synthetic_fixtures"]
    need(sf["min_predeclared_deterministic"] == 6 and sf["min_clean_no_change"] == 2 and
         sf["min_boundary_adverse"] == 2 and sf["counts_as_independent_natural_evidence"] is False,
         "synthetic fixture minima")
    li = g["listening"]
    need(li["min_independent_qualified_listeners"] == 3 and li["min_clips"] == 6 and
         li["protocol"] == "RANDOMIZED_BLINDED_LEVEL_MATCHED_PAIRED" and
         li["reporting"] == "CLIP_LEVEL_MEDIANS_AND_INDIVIDUAL_DISAGREEMENTS" and
         li["reject_conditions"] == ["severe_introduced_artifact", "systematic_loss_vs_mature_comparator"] and
         li["executed_by_A04"] is False, "listening gate")
    need(g["failure_abstain_reporting"] == "ALL_FAILURES_AND_ABSTENTIONS_COUNTED_AND_REPORTED", "failure reporting")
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
             f["mature_baseline"]["source"] and len(f["synthetic_controls"]) >= 5 and
             f["independent_reference_isolation"], "family contract " + fid)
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
            need([(x["metric"], x["op"], x["value"]) for x in u["gates"]] == _GATES[uid], "gates " + uid)
            seen.append(uid)
    need(len(seen) == 22 and len(set(seen)) == 22, "22 unit denominator")
    need(set(fam["B01"]["listening"]["explicit_unit_gates"]) ==
         _LISTEN_UNITS & {u["id"] for u in fam["B01"]["units"]}, "B01 explicit listening")
    need(set(fam["B02"]["listening"]["explicit_unit_gates"]) ==
         _LISTEN_UNITS & {u["id"] for u in fam["B02"]["units"]}, "B02 explicit listening")
    need(set(fam["B03"]["listening"]["explicit_unit_gates"]) ==
         _LISTEN_UNITS & {u["id"] for u in fam["B03"]["units"]}, "B03 explicit listening")
    need(set(fam["C01"]["listening"]["explicit_unit_gates"]) ==
         _LISTEN_UNITS & {u["id"] for u in fam["C01"]["units"]}, "C01 explicit listening")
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
         vc["admission_effect"] == "VALIDATION_GATE_ONLY_NO_RUNTIME_AUTHORITY" and
         vc["validator"].endswith("a04/validate_admission.py"), "validation contract")
    need(len(a["experience"]) >= 6, "experience")
    return True


def negatives(a, raws, blobs12):
    inv_raw, fr_raw, sel_raw, dag_raw = raws
    ms = [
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
    for i, fn in enumerate(ms):
        v = copy.deepcopy(a)
        fn(v)
        try:
            validate(v, inv_raw, fr_raw, sel_raw, dag_raw, blobs12)
        except ValueError:
            continue
        raise AssertionError("negative %d accepted" % i)
    return len(ms)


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
    print("A04 admission contract PASS; negative controls", negatives(a, raws, blobs12))
