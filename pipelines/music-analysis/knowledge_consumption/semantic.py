"""R3 reviewable claim-level contracts; source claims remain immutable.
No arbitrary expressions, inferred rights, or automatic claim acceptance.
"""
import hashlib,json,re,unicodedata
from .compile_overlay import LANGS
# Explicitly curated concepts / candidate inputs / independent conditions. A condition
# token is a requirement, not a claim that the pipeline measures or verifies it.
ROWS = """
K01-CL-02-04-01|cents,frequency|frequency_pair|positive_same_unit_frequency_pair
K01-CL-02-04-02|cents,frequency|reference_frequency,cents_offset|positive_reference_and_offset
K01-CL-02-06-01|tuning,provenance,cents|native_frequency,mapping_rule|native_labels_reference_performer_and_tolerance
K01-CL-05-05-01|harmony,functional_tonality|chord_sequence,key_context|specified_functional_tonal_model
K01-CL-05-11-01|harmony,voicing|chord_notes,root_bass|specified_tertian_structure_and_root
K02-CL-CO-04|composition,harmony,rhythm|alternatives,intent_constraints|style_intent_and_matched_comparison
K02-CL-CO-35|lexical_tone,lyrics,melody|syllable_alignment,melodic_direction|language_tone_targets_surface_reading_and_meaning
K02-CL-CO-36|lexical_tone,myanmar_tradition|historical_record|specific_1981_tradition_and_repertoire
K03-CL-AR23|voicing,arrangement,harmony|note_registers,chord_notes|independent_register_and_voicing_reference
K05-CL-VS08|frequency,pitch|waveform,periodicity|stable_periodicity_and_filter_conditions
K05-CL-VS11|frequency,pitch|periodicity|independent_window_periodicity_reference
K05-CL-VS19|lyrics,phonology|transcript|language_and_transcription_level_reference
K05-CL-VS20|pitch,phonology|pitch_frames,voicing|independent_voicing_and_periodicity_reference
K05-CL-VS21|lyrics,lexical_tone,phonology|syllable_alignment,syllable_duration|language_specific_prosody_and_meaning_reference
K07-CL-AC05|frequency,pitch|waveform,spectrum|fundamental_partial_series_and_perception_reference
K07-CL-AC32|acoustics,stationarity|window_event|window_support_time_origin_and_independent_process_assumptions
K08-CL-DA22|separation,evaluation|estimated_stems|dataset_source_category_version_and_clean_reference
K08-CL-DA23|separation,evaluation|estimated_stems|clean_target_interference_and_artifact_reference
K09-CL-MP01|provenance,arrangement|content_identity|object_source_region_render_identity_reference
K09-CL-MP08|pitch,performance|pitch_frames|authorized_original_pitch_and_expression_reference
K09-CL-MP16|loudness,production|level_proxies|calibrated_integrated_loudness_peak_and_lra_reference
K09-CL-MP25|provenance,production|content_identity|path_object_version_and_dependency_reference
K09-CL-MP40|loudness,production|level_proxies|bs1770_gating_r128_lra_calibrated_reference
K10-CL-EV03|pitch,evaluation|pitch_frames,voicing|time_aligned_f0_voicing_and_cents_tolerance
K10-CL-EV07|harmony,evaluation|chord_candidates|independent_root_quality_bass_and_unknown_labels
K10-CL-EV10|melody,evaluation|note_candidates|independent_onset_offset_pitch_and_tolerance
K10-CL-EV11|arrangement,evaluation,voicing|stem_activity|partial_label_mask_fixed_event_voice_reference
K10-CL-EV12|lyrics,alignment,evaluation|transcript|independent_text_time_and_editable_event_identity_reference
K10-CL-EV17|lyrics,performance,evaluation|transcript|native_listener_pronunciation_expression_timbre_reference
K11-CL-AM21|separation,production,provenance|estimated_stems,content_identity|authorized_clean_reference_isolated_stage_comparison
K13-CL-LA02|lexical_tone,phonology|pitch_frames,syllable_duration,phonation|burmese_speech_multi_cue_perception_reference
K13-CL-LA03|lexical_tone,myanmar_tradition,melody|historical_record,syllable_alignment|specific_tradition_and_lexical_melodic_reference
K13-CL-LA11|unicode,lyrics,phonology|raw_text,normalized_text|script_language_mapping_dictionary_version_reference
K13-CL-LA13|lexical_tone,melody,alignment|melodic_direction,syllable_alignment|language_specific_surface_tone_and_intelligibility_reference
K15-CL-GV01|rights,provenance|contribution_identity|independent_role_and_rights_documentation
K15-CL-GV07|rights,provenance|content_identity|work_take_stem_project_mix_file_identity_reference
K15-CL-GV14|rights,authorization|authorization_document|subject_project_operator_use_territory_term_audience_approval
K15-CL-GV17|rights,authorization|authorization_document|exact_subject_project_operator_local_use_term_audience_approval
K15-CL-GV20|rights,privacy,data_flow|data_flow|linkability_and_access_scope_reference
K15-CL-GV21|rights,provenance,data_flow|data_flow|source_qualification_and_derivation_chain_reference
K16-CL-MU03|culture,similarity|similarity_candidate|dated_reliable_contact_or_adaptation_evidence
K16-CL-MU16|culture,identity|language_observation|community_self_identification_or_documented_work_context
K16-CL-MU22|tuning,culture,myanmar_tradition|native_frequency,mapping_rule|instrument_repertoire_athan_usage_and_native_reference
K17-CL-MC22|perception,harmony,culture|listener_study|matched_listener_population_stimuli_and_task
"""
def rows():
    result={}
    for line in ROWS.strip().splitlines():
        ref,concepts,obs,required=line.split("|")
        i=ref+"@1"
        if i in result:raise ValueError("duplicate semantic contract")
        result[i]={"concepts":concepts.split(","),"candidate_inputs":obs.split(","),"reference_conditions":[required],"status":"PROPOSED_REVIEW_REQUIRED"}
    return result
CONTRACTS=rows()
ALIASES={
 "cents":"音分","frequency":"频率","tuning":"调律","harmony":"和声|和弦","functional_tonality":"功能调性",
 "voicing":"声部配置|转位","composition":"作曲","rhythm":"节奏","lexical_tone":"词汇声调|声调",
 "lyrics":"歌词","melody":"旋律","myanmar_tradition":"缅甸传统音乐","arrangement":"编曲","pitch":"音高|基频",
 "phonology":"音系|音素","acoustics":"声学","stationarity":"平稳性","separation":"人声分离|音源分离",
 "evaluation":"评价","provenance":"来源|溯源","performance":"演唱","loudness":"响度",
 "production":"混音|制作","alignment":"对齐","unicode":"文字规范化","rights":"权利|版权",
 "authorization":"授权","privacy":"隐私","data_flow":"数据流","culture":"音乐文化","identity":"身份",
 "similarity":"相似性","perception":"听觉感知"
}
def norm(s):return unicodedata.normalize("NFKC",s).strip().casefold()
def concept_id(value):
    if not isinstance(value,str) or len(value)>128:raise ValueError("invalid concept")
    q=norm(value)
    matches=[k for k,v in ALIASES.items() if q in {norm(k),*(norm(x) for x in v.split("|"))}]
    if len(matches)!=1:raise ValueError("UNKNOWN_OR_AMBIGUOUS_CONCEPT")
    return matches[0]
def query(bundle,concepts,language,mode="all"):
    """Exact vocabulary lookup over all 44, independent of legacy stage root lists.
    No free-text substring fallback or automatic tool dispatch.
    """
    if language not in LANGS or mode not in ("all","any") or not isinstance(concepts,list) or not 1<=len(concepts)<=4:raise ValueError("query bounds")
    ids=sorted({concept_id(x) for x in concepts});wanted=set(ids)
    roots=[i for i,c in bundle["claims"].items() if (wanted<=set(c["semantic"]["concepts"]) if mode=="all" else bool(wanted&set(c["semantic"]["concepts"])))]
    from .discovery import resolve_roots
    out=resolve_roots(bundle,roots,language)
    return out|{"concepts":ids,"match_mode":mode,"matched_roots":sorted(roots),"status":"REVIEW_REQUIRED" if out["review_refs"] else "NO_SCOPED_MATCH","dispatch_authorized":False,"acceptedClaims":0}
def lossless_clauses(text):
    """Exact repeated clauses only: dictionary plus positional stream round-trips
    every original separator, space and code point. Never claims semantic equivalence
    of a shortened prose rendering.
    """
    parts=re.split(r"([；;])",text);dictionary=[];indices=[]
    for part in parts:
        if part not in dictionary:dictionary.append(part)
        indices.append(dictionary.index(part))
    return {"dictionary":dictionary,"positions":indices,"sha256":hashlib.sha256(text.encode()).hexdigest()}
def restore(view):
    s="".join(view["dictionary"][i] for i in view["positions"])
    if hashlib.sha256(s.encode()).hexdigest()!=view["sha256"]:raise ValueError("source text drift")
    return s
# Narrow expert-review proposals, not new claim IDs or admitted assertions.
SPLITS={
 "K01-CL-02-06-01@1":["representation_fidelity","quantization_method","cultural_non_equivalence"],
 "K07-CL-AC05@1":["harmonic_index","overtone_index","mathematical_period","perceived_pitch","ideal_pipe_boundary"],
 "K09-CL-MP16@1":["integrated_loudness","sample_peak","true_peak","lra","proxy_limit"],
 "K17-CL-MC22@1":["study_population","stimulus_and_task","reported_statistic","non_generalization"],
 "K01-CL-05-05-01@1":["functional_model_scope","progression_example","isolated_label_limit"],
 "K02-CL-CO-04@1":["comparison_protocol","intent_and_hard_constraints","aesthetic_validation"],
 "K02-CL-CO-35@1":["direction_prescreen","surface_reading_condition","intelligibility_limit"],
 "K05-CL-VS20@1":["periodicity_applicability","voicing_gate","estimate_reliability"],
 "K05-CL-VS21@1":["language_specific_prosody","duration_evidence_limit"],
 "K08-CL-DA22@1":["mixture_consistency","source_reference_contract","dataset_identity"],
 "K08-CL-DA23@1":["target_retention","interference_leakage","artifact_error"],
 "K09-CL-MP40@1":["loudness_gating_definition","lra_statistics","proxy_non_equivalence"],
 "K10-CL-EV17@1":["text_accuracy","native_listener_pronunciation","expression_timbre","contrasting_fixture"],
 "K11-CL-AM21@1":["stage_provenance","error_attribution","authorized_isolation","stop_or_remeasure"],
 "K15-CL-GV01@1":["role_identity","contribution_fixture","economic_rights_boundary"],
 "K15-CL-GV07@1":["asset_identity_model","identity_fixture","hash_vs_path"],
 "K15-CL-GV14@1":["rights_dimensions","bounded_permission_fixture","excluded_uses"],
 "K15-CL-GV17@1":["operator_scope","local_permission_fixture","prohibited_transfer_training"],
 "K15-CL-GV20@1":["pseudonym_linkability","aggregation_boundary","access_minimization_fixture"],
 "K15-CL-GV21@1":["derivation_trace","qualification_change_propagation","copyright_and_deletion_limit"],
 "K16-CL-MU03@1":["similarity_observation","historical_influence_evidence","counterexample"],
 "K16-CL-MU16@1":["work_context_label","individual_identity_boundary","unknown_fixture"],
 "K10-CL-EV03@1":["metric_definition","octave_error_fixture","voicing_precondition"],
 "K10-CL-EV07@1":["chord_label_dimensions","major_minor_fixture","inversion_fixture","known_absence_vs_unknown"],
 "K10-CL-EV10@1":["onset_pitch_metric","offset_metric","numeric_fixture"],
 "K10-CL-EV11@1":["partial_label_mask","fixed_voice_identity","two_event_fixture","unknown_reference"],
 "K10-CL-EV12@1":["text_accuracy","time_accuracy","numeric_fixture","editable_event_identity","authorized_lossy_export"],
 "K13-CL-LA02@1":["speech_multicue_principle","gruber_study_scope","no_absolute_hz_rule"],
 "K13-CL-LA03@1":["lexical_melody_risk","garfias_historical_observation","candidate_duration_example"],
 "K13-CL-LA11@1":["script_vs_language","unicode_scope","reversible_text_layers","dictionary_identity"],
 "K13-CL-LA13@1":["melody_direction_fixture","language_tone_descriptors","english_chinese_study_scope","candidate_only_metric"],
 "K16-CL-MU22@1":["harp_mapping_example","athan_context","non_equivalence_guard"],
}
EDGE_PROPOSALS={
 ("K13-CL-LA13@1","K13-CL-LA03@1"):"SPLIT_GENERAL_AND_HISTORICAL_THEN_REVIEW_COMPARATIVE_EVIDENCE",
 ("K13-CL-LA03@1","K13-CL-LA02@1"):"REVIEW_SPEECH_BACKGROUND_VS_SINGING_PREMISE",
}
def annotate_semantics(i,c):
    r=CONTRACTS[i]
    if not set(r["concepts"])<=set(ALIASES):raise ValueError("concept drift")
    fields={"statement":c["claim"]["statement"],"condition":c["context"]["condition"],"limits":c["claim"]["limits"]}
    return r|{"source_views":{k:lossless_clauses(v) for k,v in fields.items()},
        "split_proposal":SPLITS.get(i,[]),"split_status":"PROPOSED_EXPERT_REVIEW" if i in SPLITS else "NO_SPLIT_DECISION",
        "dependency_dispositions":[{"edge":e,"effective":"REQUIRED_UNCHANGED","proposal":EDGE_PROPOSALS.get((i,e["to"]),"RETAIN_PENDING_REVIEW")} for e in c["required_edges"]]}
