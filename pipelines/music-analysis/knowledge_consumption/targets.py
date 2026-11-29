"""Proposed per-claim consumption goals. No source edge or admission is changed.
Explicit supported symbolic operations, candidate tool readiness and unavailable
verification conditions. Declared goal/model is not empirical truth.
"""
import math
# claim | verification objective | supported candidate proxy (or NONE) |
# scope/model specific discriminator | separable target-only conditions
ROWS="""
K01-CL-02-04-01|signed_frequency_ratio|NONE|same_frequency_unit|positive_frequency_pair,direction
K01-CL-02-04-02|inverse_frequency_ratio|NONE|same_frequency_unit|positive_reference,finite_offset
K01-CL-02-06-01|native_mapping_preservation|NONE|native_tuning|native_label,reference_frequency,performer_context,mapping_rule,tolerance
K01-CL-05-05-01|functional_progression|NONE|functional_tonal_model|key,progression
K01-CL-05-11-01|tertian_chord_structure|NONE|tertian_model|root,bass,register
K02-CL-CO-04|matched_composition_comparison|NONE|declared_style|intent,hard_constraints,matched_alternatives,listening_evaluation
K02-CL-CO-35|language_specific_direction_prescreen|NONE|language_and_surface_prosody|dialect,surface_reading,syllable_alignment,meaning,intelligibility
K02-CL-CO-36|historical_tone_two_observation|NONE|specific_historical_tradition|historical_author,year,repertoire,source_locator
K03-CL-AR23|register_and_voicing_comparison|NONE|chord_identity|register,voicing,instrument
K05-CL-VS08|periodicity_vs_spectral_peak|NONE|specified_filter_model|periodicity,window,nonzero_components
K05-CL-VS11|periodicity_classification|NONE|window_stability_criterion|window,periodicity,stability_criterion
K05-CL-VS19|transcription_layer_discrimination|transcript|language_transcription_level|dialect,phonetic_reference
K05-CL-VS20|voicing_and_f0_applicability|pitch_frames|independent_voicing|window,voicing,periodicity,estimator_reliability
K05-CL-VS21|syllable_prosodic_function|NONE|language_and_surface_prosody|dialect,syllable_alignment,duration,prosodic_function,meaning
K07-CL-AC05|harmonic_index_vs_perceptual_pitch|NONE|fundamental_partial_series|fundamental,partial_series,mathematical_period,perception_reference
K07-CL-AC32|stationarity_not_window_similarity|NONE|stochastic_process_model|window_support,event_identity,time_origin
K08-CL-DA22|source_reference_and_mixture_consistency|estimated_stems|dataset_source_definition|dataset,version,source_categories,timebase,channels,clean_reference
K08-CL-DA23|target_interference_artifact_separation|estimated_stems|matched_source_reference|clean_target,interference,artifact_reference,timebase
K09-CL-MP01|stable_asset_object_identity|content_identity|object_not_content_identity|object_id,source_id,region,render_id,version
K09-CL-MP08|pitch_edit_expression_preservation|pitch_frames|authorized_edit_intent|original_pitch,target_pitch,expression,authorized_edit
K09-CL-MP16|distinct_calibrated_level_metrics|level_proxies|calibrated_metric_definition|standard_version,calibration,integrated_loudness,sample_peak,true_peak,lra
K09-CL-MP25|versioned_asset_dependency|content_identity|object_not_content_identity|path,object_id,content_id,version,dependency
K09-CL-MP40|standard_loudness_gating_and_lra|level_proxies|bs1770_r128_model|bs1770_version,gating,lra_window,calibration
K10-CL-EV03|octave_sensitive_pitch_evaluation|pitch_frames|voiced_time_aligned_reference|reference_f0,time_alignment,voicing,cents_tolerance
K10-CL-EV07|chord_root_quality_bass_and_unknown_evaluation|chord_candidates|declared_chord_vocabulary|reference_root,quality,bass,unknown_mask
K10-CL-EV10|onset_offset_pitch_matching|note_candidates|declared_event_matching|reference_onset,offset,pitch,time_alignment,matching,tolerance
K10-CL-EV11|partial_instrument_and_fixed_voice_evaluation|stem_activity|fixed_event_identity|partial_label_mask,event_id,voice_id,instrument_reference
K10-CL-EV12|text_time_editable_identity_evaluation|transcript|language_tokenization_and_timebase|text_reference,tokenization,time_reference,event_identity,export_authorization
K10-CL-EV17|native_listener_and_expression_evaluation|transcript|language_listener_scope|native_listener,pronunciation,meaning,expression,timbre
K11-CL-AM21|stage_error_attribution|estimated_stems,content_identity|authorized_matched_isolation|source_identity,stage_version,clean_reference,isolation,authorization
K13-CL-LA02|burmese_speech_multicue_study|NONE|specific_speech_stimulus|language,speech,stimulus_design,listener_sample,phonation,duration,f0
K13-CL-LA03|historical_lexical_melody_risk|NONE|specific_historical_tradition|historical_author,tradition,repertoire,lexical_reference,melodic_reference
K13-CL-LA11|reversible_script_language_layers|NONE|script_and_dictionary_scope|script,language,dialect,unicode_version,dictionary_version,span_identity
K13-CL-LA13|language_specific_melodic_direction_study|NONE|en_zh_study_vs_myanmar_background|study_language,surface_reading,melody_direction,meaning,intelligibility
K15-CL-GV01|role_vs_economic_rights|NONE|object_contribution_scope|contribution_role,asset_identity,rights_document
K15-CL-GV07|work_take_stem_project_mix_identity|content_identity|asset_object_scope|work,take,stem,project,mix,file,content_identity
K15-CL-GV14|specific_contract_rights|NONE|specific_authorization_scope|subject,project,operator,use,territory,term,audience,approval
K15-CL-GV17|specific_local_operator_permission|NONE|specific_authorization_scope|subject,project,operator,local_use,term,audience,approval
K15-CL-GV20|linkability_and_access_scope|NONE|specific_data_flow|data_flow,linkability,access_scope,aggregation
K15-CL-GV21|source_qualification_propagation|NONE|specific_derivation_graph|data_flow,source_qualification,derivation,version,rights
K16-CL-MU03|similarity_vs_historical_influence|NONE|dated_contact_scope|similarity_reference,dated_contact,adaptation,source_reliability
K16-CL-MU16|work_context_vs_person_identity|NONE|documented_community_context|work_context,community_self_identification,identity_boundary
K16-CL-MU22|native_tuning_and_athan_scope|NONE|specific_instrument_tradition|instrument,repertoire,native_reference,athan_context,source_quality
K17-CL-MC22|population_specific_listener_statistic|NONE|specific_study_population|listener_population,stimuli,task,statistic,study_scope
"""
GOALS={}
for line in ROWS.strip().splitlines():
    ref,target,proxy,scope,dimensions=line.split('|')
    GOALS[ref+'@1']={'verification_target':target,'candidate_proxies':[] if proxy=='NONE' else proxy.split(','),'scope_discriminator':scope,'target_conditions':dimensions.split(',')}
SYMBOLIC={'K01-CL-02-04-01@1':'signed_cents','K01-CL-02-04-02@1':'inverse_cents','K01-CL-05-11-01@1':'tertian_pitch_class_identity','K07-CL-AC05@1':'harmonic_ratio_with_declared_tolerance'}
AUTH={'K09-CL-MP08@1','K10-CL-EV12@1','K11-CL-AM21@1','K15-CL-GV01@1','K15-CL-GV14@1','K15-CL-GV17@1','K15-CL-GV20@1','K15-CL-GV21@1'}
VARIANTS={
 'K05-CL-VS20@1':{'periodicity_applicability':('window','voicing','periodicity'),'f0_reliability':('window','voicing','periodicity','estimator_reliability')},
 'K07-CL-AC05@1':{'harmonic_number':('fundamental','partial_series'),'mathematical_period':('mathematical_period','partial_series'),'perceptual_pitch':('perception_reference',)},
 'K09-CL-MP16@1':{'integrated_loudness':('standard_version','calibration','integrated_loudness'),'sample_peak':('standard_version','calibration','sample_peak'),'true_peak':('standard_version','calibration','true_peak'),'lra':('standard_version','calibration','lra')},
 'K10-CL-EV07@1':{'root_quality':('chord_vocabulary','reference_root','quality','unknown_mask'),'inversion':('chord_vocabulary','reference_root','quality','bass','unknown_mask')},
 'K10-CL-EV11@1':{'partial_instrument_labels':('partial_label_mask','instrument_reference'),'fixed_voice_identity':('event_id','voice_id','instrument_reference')},
 'K10-CL-EV12@1':{'text_accuracy':('text_reference','tokenization'),'word_time_accuracy':('text_reference','tokenization','time_reference'),'editable_export':('text_reference','tokenization','time_reference','event_identity','export_authorization')},
 'K09-CL-MP08@1':{'pitch_expression_comparison':('original_pitch','target_pitch','expression'),'authorized_edit':('original_pitch','target_pitch','expression','authorized_edit')},
}
def annotate(ref,c):
    spec=GOALS[ref]
    from .predicates import CONTRACTS,dimension_kind
    role,dimensions=CONTRACTS[ref]
    conditions=[]
    for d in dimensions:
        category=dimension_kind(d)
        # "project" for GV07 is object identity, not a rights assertion.
        if ref=='K15-CL-GV07@1' and d=='project':category='PROVENANCE'
        if d in ('authorized_edit','export_authorization','authorization','approval','rights','rights_document','access_scope') or ref in ('K15-CL-GV14@1','K15-CL-GV17@1'):
            phase='AUTHORITY_SEPARATE'
        elif role in ('REPORTED_RESEARCH','COMPARATIVE_CASE'):phase='COMPARATIVE_SOURCE_SCOPE'
        elif ref in ('K01-CL-02-04-01@1','K01-CL-02-04-02@1'):phase='SYMBOLIC_VALUE_PREMISE'
        elif ref=='K07-CL-AC05@1' and d=='fundamental':phase='SYMBOLIC_OR_INDEPENDENT_TARGET'
        elif ref=='K01-CL-05-11-01@1' and d in ('tertian_model','root'):phase='SYMBOLIC_OR_INDEPENDENT_TARGET'
        elif category=='DOMAIN_SCOPE':phase='DECLARED_OR_INDEPENDENT_SCOPE'
        elif category=='PROVENANCE':phase='INDEPENDENT_PROVENANCE'
        elif category=='SYMBOLIC_PREMISE':phase='TARGET_MODEL_OR_VALUE_PREMISE'
        else:phase='INDEPENDENT_TARGET_REFERENCE'
        # Exact targets matter: optional bass/register for pitch-class identity;
        # export permission is conditional on export, not text accuracy.
        when='TARGET_VERIFICATION'
        if ref=='K01-CL-05-11-01@1' and d in ('bass','register'):when='VOICING_OR_INVERSION_TARGET_ONLY'
        if ref=='K10-CL-EV12@1' and d in ('event_identity','export_authorization'):when='EDITABLE_EXPORT_TARGET_ONLY'
        if ref=='K09-CL-MP08@1' and d=='authorized_edit':when='EDIT_TARGET_ONLY'
        conditions.append({'kind':d,'category':category,'phase':phase,'required_when':when,
          'implementation':'SYMBOLIC_OPERATION' if ref in SYMBOLIC and phase in ('SYMBOLIC_VALUE_PREMISE','SYMBOLIC_OR_INDEPENDENT_TARGET') else 'EXTERNAL_OR_UNIMPLEMENTED',
          'unknown':'BLOCK_THIS_TARGET_NOT_CANDIDATE_COLLECTION'})
    variants={k:list(v) for k,v in VARIANTS.get(ref,{}).items()}
    if any(not set(v)<=set(dimensions) for v in variants.values()):raise ValueError('goal variant dimension drift')
    return dict(spec,conditions=conditions,verification_variants=variants,symbolic_operation=SYMBOLIC.get(ref),authorization_target=ref in AUTH,
       comparison_only=c['scope']['usage']=='COMPARATIVE_REFERENCE_ONLY' or role in ('REPORTED_RESEARCH','COMPARATIVE_CASE'),
       scope=c['scope'],sufficient_for_fact=False)
def numeric(x):return type(x) in (int,float) and math.isfinite(x)
def symbolic(ref,values):
    """Only four explicit finite symbolic operations; no empirical inference."""
    if not isinstance(values,dict):raise ValueError('symbolic values')
    if ref in ('K01-CL-02-04-01@1','K01-CL-02-04-02@1'):
        from .predicates import compute_cents
        return compute_cents(ref,values)
    if ref=='K01-CL-05-11-01@1':
        if set(values)!={'model','root_pc','pitch_classes'} or values['model']!='WESTERN_12TET_TERTIAN' or type(values['root_pc']) is not int or not 0<=values['root_pc']<=11 or not isinstance(values['pitch_classes'],list) or not 3<=len(values['pitch_classes'])<=12 or not all(type(n) is int and 0<=n<=11 for n in values['pitch_classes']):raise ValueError('tertian model/value premise')
        d={(n-values['root_pc'])%12 for n in values['pitch_classes']}
        value='MAJOR_TRIAD' if d=={0,4,7} else 'MINOR_TRIAD' if d=={0,3,7} else 'DIMINISHED_TRIAD' if d=={0,3,6} else 'AUGMENTED_TRIAD' if d=={0,4,8} else 'NOT_MATCHED_TERTIAN_TRIAD'
        return {'status':'SYMBOLIC_RESULT_ONLY','value':value,'bass':None,'inversion':None,'acceptedClaims':0,'dispatch_authorized':False}
    if ref=='K07-CL-AC05@1':
        if set(values)!={'fundamental_hz','component_hz','tolerance_ratio'} or not all(numeric(values[k]) for k in values) or values['fundamental_hz']<=0 or values['component_hz']<=0 or not 0<=values['tolerance_ratio']<=.01:raise ValueError('harmonic ratio premise')
        ratio=values['component_hz']/values['fundamental_hz']
        if not math.isfinite(ratio) or ratio>1e9:raise ValueError('harmonic ratio range')
        n=round(ratio);match=n>=1 and abs(ratio-n)<=values['tolerance_ratio']
        return {'status':'SYMBOLIC_RESULT_ONLY','value':n if match else None,'ratio':ratio,'perceptual_pitch':None,'acceptedClaims':0,'dispatch_authorized':False}
    raise ValueError('unimplemented symbolic operation')
def valid_binding(kind,bindings,mode=None,backends=None,language=None):
    """Bounded facts derived from a validated observation; no empty-list presence."""
    if not isinstance(bindings,list) or not bindings:return False
    import re
    stages={'content_identity':{None},'pitch_frames':{'vocal_pitch'},'note_candidates':{'vocal_pitch'},'transcript':{'asr_omni','asr_whisper'},'chord_candidates':{'harmony_structure'},'level_proxies':{'production'},'estimated_stems':{'separation'},'stem_activity':{'arrangement'}}
    if kind not in stages:return False
    schemas={'content_identity':{'sha256'},'pitch_frames':{'count','min_hz','max_hz'},'note_candidates':{'count','min_midi','max_midi'},'transcript':{'count','time_kind','language'},'chord_candidates':{'count','model'},'level_proxies':{'crest_factor','one_second_rms_p10_p90_db'},'estimated_stems':{'categories'},'stem_activity':{'categories'}}
    seen=set()
    for r in bindings:
        if not isinstance(r,dict) or set(r)!={'stage','identity','facts'} or (r['stage'] is not None and not isinstance(r['stage'],str)) or r['stage'] not in stages[kind] or not isinstance(r['identity'],str) or not re.fullmatch('[a-f0-9]{64}',r['identity']) or not isinstance(r['facts'],dict):return False
        f=r['facts'];stage=r['stage']
        if set(f)!=schemas[kind] or stage in seen:return False
        seen.add(stage)
        if mode=='cpu' and kind in ('pitch_frames','note_candidates','transcript','estimated_stems','stem_activity'):return False
        if kind=='transcript':
            if backends is not None and stage.split('_',1)[1] not in backends:return False
            if f['language'] not in ('my','zh','en','ja') or language is not None and f['language']!=language:return False
        if kind=='content_identity':
            if f!={'sha256':r['identity']}:return False
        elif kind in ('pitch_frames','note_candidates','transcript','chord_candidates'):
            if type(f.get('count')) is not int or f['count']<=0:return False
            if kind=='pitch_frames' and (not numeric(f.get('min_hz')) or not numeric(f.get('max_hz')) or not 65<=f['min_hz']<=f['max_hz']<=1200):return False
            if kind=='note_candidates' and (type(f.get('min_midi')) is not int or type(f.get('max_midi')) is not int or not 0<=f['min_midi']<=f['max_midi']<=127):return False
            if kind=='transcript' and f.get('time_kind')!=('input_chunk_only' if r['stage']=='asr_omni' else 'decoder_segment_candidate'):return False
            if kind=='chord_candidates' and f.get('model')!='WESTERN_12TET_TRIAD_CANDIDATE_ONLY':return False
        elif kind=='level_proxies':
            if not all(v is None or numeric(v) and v>=lo for v,lo in ((f['crest_factor'],1-1e-8),(f['one_second_rms_p10_p90_db'],0))) or all(v is None for v in f.values()):return False
        elif kind in ('estimated_stems','stem_activity'):
            if f.get('categories')!=['bass','drums','other','vocals']:return False
    return True
def present(found,kind,mode=None,backends=None,language=None):return valid_binding(kind,found.get(kind),mode,backends,language)
def evaluate(claim,goal,found,language,scope_state,mode,backends,values=None,variant=None):
    """Bounded user-selected goal with explicit positive/negative/unknown results.
    Independent conditions cannot be self-asserted. Values only used by symbolic operations.
    """
    ref=claim['claim']['id']+'@'+str(claim['claim']['revision'])
    g=claim['semantic']['goal_contract']
    if not isinstance(found,dict):raise ValueError("candidate binding map")
    if goal not in ('SYMBOLIC','COLLECT_CANDIDATE','VERIFY_TARGET','COMPARE_SOURCE','CHECK_AUTHORIZATION'):raise ValueError('unsupported goal')
    if values is not None and goal!='SYMBOLIC':raise ValueError('values only for symbolic goal')
    if language not in ('my','zh','en','ja') or mode not in ('cpu','gpu') or scope_state not in ('NOT_APPLICABLE','INSUFFICIENT_EVIDENCE','APPLICABLE') or not isinstance(backends,(tuple,list)) or any(b not in ('omni','whisper') for b in backends) or len(set(backends))!=len(backends) or mode=='cpu' and backends:raise ValueError('goal context')
    if variant is not None and (goal!='VERIFY_TARGET' or variant not in g['verification_variants']):raise ValueError('unknown verification variant')
    out={'claim_ref':ref,'goal':goal,'target':g['verification_target'],'variant':variant,'acceptedClaims':0,'dispatch_authorized':False,'fact_admission':'NONE','authorization':'NOT_GRANTED','conditions':[]}
    if language not in claim['scope']['languages'] or scope_state=='NOT_APPLICABLE':return out|{'route':'OUT_OF_SCOPE'}
    if goal=='CHECK_AUTHORIZATION':return out|{'route':'INDEPENDENT_AUTHORIZATION_REQUIRED'}
    if g['comparison_only']:return out|{'route':'COMPARATIVE_CONTEXT_ONLY'}
    if goal=='COMPARE_SOURCE':return out|{'route':'SOURCE_LOCATOR_REVIEW_ONLY'}
    if goal=='SYMBOLIC':
        if not g['symbolic_operation']:return out|{'route':'UNIMPLEMENTED_SYMBOLIC_TARGET'}
        if values is None:return out|{'route':'NEED_SYMBOLIC_VALUES'}
        try:result=symbolic(ref,values)
        except (ValueError,OverflowError,TypeError):return out|{'route':'INVALID_SYMBOLIC_PREMISE'}
        return out|{'route':'SYMBOLIC_RESULT_ONLY','result':result}
    proxies=g['candidate_proxies']
    from .predicates import TOOLS
    for k in proxies:
        tool,resource=TOOLS[k];enabled=(resource=='cpu' or mode=='gpu') and (tool!='asr' or bool(backends))
        out['conditions'].append({'kind':k,'state':'CANDIDATE_PRESENT' if present(found,k,mode,backends,language) else 'CANDIDATE_INVALID' if k in found else 'UNKNOWN','tool':tool,'resource_available':enabled})
    if goal=='COLLECT_CANDIDATE':
        if not proxies:return out|{'route':'UNIMPLEMENTED_CANDIDATE_TARGET'}
        if all(present(found,k,mode,backends,language) for k in proxies):return out|{'route':'CANDIDATE_AVAILABLE_NOT_VERIFIED'}
        if any(c['state']=='CANDIDATE_INVALID' for c in out['conditions']):return out|{'route':'INVALID_CANDIDATE_BINDING'}
        return out|{'route':'REQUEST_BOUNDED_MEASUREMENT' if all(c['resource_available'] or c['state']=='CANDIDATE_PRESENT' for c in out['conditions']) else 'DEFER_RESOURCE_UNAVAILABLE'}
    # Collection completeness never entails target validation. Missing external
    # requirements are explicit, and conditional requirements are not asserted.
    selected=set(g['verification_variants'][variant]) if variant is not None else {c['kind'] for c in g['conditions'] if c['required_when']=='TARGET_VERIFICATION'}
    out['conditions'] += [dict(c,state='UNKNOWN',reason='INDEPENDENT_OR_UNIMPLEMENTED') for c in g['conditions'] if c['kind'] in selected]
    return out|{'route':'NEED_INDEPENDENT_TARGET_EVIDENCE',
                'conditional_requirements':[c for c in g['conditions'] if c['kind'] not in selected]}
