"""R5 candidate contract: typed inputs, defined computations, bounded advice.
No external reference or authorization can be supplied by these candidate observations.
"""
import math
# Explicit individual reference dimensions rather than one compound label.
# Same stable IDs, none of these labels is evidence or a new claim.
ROWS="""
K01-CL-02-04-01|DEFINITION|frequency_unit,positive_frequency_pair,direction
K01-CL-02-04-02|DEFINITION|reference_frequency_unit,positive_reference,finite_offset
K01-CL-02-06-01|METHOD|native_label,reference_frequency,performer_context,mapping_rule,tolerance
K01-CL-05-05-01|METHOD|functional_tonal_model,key,progression
K01-CL-05-11-01|DEFINITION|tertian_model,root,bass,register
K02-CL-CO-04|METHOD|style,intent,hard_constraints,matched_alternatives,listening_evaluation
K02-CL-CO-35|METHOD|language,dialect,surface_reading,syllable_alignment,meaning,intelligibility
K02-CL-CO-36|REPORTED_RESEARCH|historical_author,year,tradition,repertoire,source_locator
K03-CL-AR23|METHOD|chord_identity,register,voicing,instrument
K05-CL-VS08|DEFINITION|periodicity,window,nonzero_components,filter_model
K05-CL-VS11|DEFINITION|window,periodicity,stability_criterion
K05-CL-VS19|DEFINITION|language,dialect,transcription_level,phonetic_reference
K05-CL-VS20|METHOD|window,voicing,periodicity,estimator_reliability
K05-CL-VS21|METHOD|language,dialect,syllable_alignment,duration,prosodic_function,meaning
K07-CL-AC05|DEFINITION|fundamental,partial_series,mathematical_period,perception_reference
K07-CL-AC32|DEFINITION|window_support,event_identity,time_origin,stochastic_process_model
K08-CL-DA22|METHOD|dataset,version,source_categories,timebase,channels,clean_reference
K08-CL-DA23|METHOD|clean_target,interference,artifact_reference,timebase
K09-CL-MP01|METHOD|object_id,source_id,region,render_id,version
K09-CL-MP08|METHOD|original_pitch,target_pitch,expression,authorized_edit
K09-CL-MP16|METHOD|standard_version,calibration,integrated_loudness,sample_peak,true_peak,lra
K09-CL-MP25|METHOD|path,object_id,content_id,version,dependency
K09-CL-MP40|METHOD|bs1770_version,gating,lra_window,calibration
K10-CL-EV03|METHOD|reference_f0,time_alignment,voicing,cents_tolerance
K10-CL-EV07|METHOD|chord_vocabulary,reference_root,quality,bass,unknown_mask
K10-CL-EV10|METHOD|reference_onset,offset,pitch,time_alignment,matching,tolerance
K10-CL-EV11|METHOD|partial_label_mask,event_id,voice_id,instrument_reference
K10-CL-EV12|METHOD|text_reference,tokenization,time_reference,event_identity,export_authorization
K10-CL-EV17|METHOD|language,native_listener,pronunciation,meaning,expression,timbre
K11-CL-AM21|METHOD|source_identity,stage_version,clean_reference,isolation,authorization
K13-CL-LA02|REPORTED_RESEARCH|language,speech,stimulus_design,listener_sample,phonation,duration,f0
K13-CL-LA03|REPORTED_RESEARCH|historical_author,tradition,repertoire,lexical_reference,melodic_reference
K13-CL-LA11|METHOD|script,language,dialect,unicode_version,dictionary_version,span_identity
K13-CL-LA13|REPORTED_RESEARCH|study_language,surface_reading,melody_direction,meaning,intelligibility
K15-CL-GV01|METHOD|contribution_role,asset_identity,rights_document
K15-CL-GV07|METHOD|work,take,stem,project,mix,file,content_identity
K15-CL-GV14|COMPARATIVE_CASE|subject,project,operator,use,territory,term,audience,approval
K15-CL-GV17|COMPARATIVE_CASE|subject,project,operator,local_use,term,audience,approval
K15-CL-GV20|METHOD|data_flow,linkability,access_scope,aggregation
K15-CL-GV21|METHOD|data_flow,source_qualification,derivation,version,rights
K16-CL-MU03|METHOD|similarity_reference,dated_contact,adaptation,source_reliability
K16-CL-MU16|METHOD|work_context,community_self_identification,identity_boundary
K16-CL-MU22|REPORTED_RESEARCH|instrument,repertoire,native_reference,athan_context,source_quality
K17-CL-MC22|REPORTED_RESEARCH|listener_population,stimuli,task,statistic,study_scope
"""
CONTRACTS={}
for line in ROWS.strip().splitlines():
    ref,role,dimensions=line.split('|');CONTRACTS[ref+'@1']=(role,dimensions.split(','))
# Only explicit operations with supported inputs. No execution granted by this map.
TOOLS={
 'pitch_frames':('vocal_pitch','gpu'), 'note_candidates':('vocal_pitch','gpu'),
 'transcript':('asr','gpu'), 'chord_candidates':('harmony_structure','cpu'),
 'level_proxies':('production','cpu'), 'estimated_stems':('separation','gpu'),
 'stem_activity':('arrangement','gpu'), 'content_identity':('content_hash','cpu')
}
# All original edges preserved. These are proposed semantic roles; not adopted source edges.
EDGES="""
K01-CL-02-04-02|K01-CL-02-04-01|DEFINITION_PREMISE
K01-CL-02-06-01|K01-CL-02-04-01|DEFINITION_PREMISE
K01-CL-02-06-01|K01-CL-02-04-02|DEFINITION_PREMISE
K05-CL-VS11|K05-CL-VS08|DEFINITION_PREMISE
K05-CL-VS20|K05-CL-VS11|DEFINITION_PREMISE
K09-CL-MP25|K09-CL-MP01|REPRESENTATION_PREMISE
K09-CL-MP40|K09-CL-MP16|NECESSARY_METRIC_PREMISE
K10-CL-EV03|K05-CL-VS20|CONDITIONAL_MEASUREMENT_PREMISE
K10-CL-EV07|K02-CL-CO-04|BACKGROUND_CANDIDATE
K10-CL-EV10|K09-CL-MP01|REPRESENTATION_PREMISE
K10-CL-EV11|K09-CL-MP01|REPRESENTATION_PREMISE
K10-CL-EV12|K09-CL-MP01|REPRESENTATION_PREMISE
K10-CL-EV17|K05-CL-VS08|BACKGROUND_CANDIDATE
K13-CL-LA03|K13-CL-LA02|BACKGROUND_CANDIDATE
K13-CL-LA13|K13-CL-LA03|BACKGROUND_CANDIDATE
K15-CL-GV01|K09-CL-MP01|REPRESENTATION_PREMISE
K15-CL-GV07|K09-CL-MP25|REPRESENTATION_PREMISE
K15-CL-GV14|K15-CL-GV01|CONDITIONAL_RIGHTS_CONTEXT
K15-CL-GV14|K15-CL-GV07|CONDITIONAL_RIGHTS_CONTEXT
K15-CL-GV17|K15-CL-GV14|CONDITIONAL_RIGHTS_CONTEXT
K15-CL-GV20|K15-CL-GV14|BACKGROUND_CANDIDATE
K15-CL-GV20|K15-CL-GV17|BACKGROUND_CANDIDATE
K15-CL-GV21|K15-CL-GV14|BACKGROUND_CANDIDATE
K15-CL-GV21|K15-CL-GV17|BACKGROUND_CANDIDATE
K16-CL-MU22|K01-CL-02-06-01|REPRESENTATION_PREMISE
"""
EDGE_ROLES={}
for line in EDGES.strip().splitlines():
    a,b,r=line.split('|');EDGE_ROLES[a+'@1',b+'@1']=r
# Typed categories differentiate review dimensions; actual independent reviewer must
# verify each, not just repeat the dimension names in a receipt.
SCOPE_DIMENSIONS=set("language dialect script speech tradition repertoire style functional_tonal_model tertian_model chord_vocabulary study_language listener_population study_scope".split())
MATH_DIMENSIONS=set("frequency_unit positive_frequency_pair direction reference_frequency_unit positive_reference finite_offset fundamental partial_series mathematical_period nonzero_components stochastic_process_model".split())
RIGHTS_DIMENSIONS=set("subject project operator use local_use territory term audience approval authorized_edit authorization rights rights_document export_authorization access_scope".split())
PROVENANCE_DIMENSIONS=set("historical_author year source_locator dataset version standard_version bs1770_version source_quality source_reliability source_qualification derivation source_identity stage_version unicode_version dictionary_version".split())
def dimension_kind(k):
    if k in SCOPE_DIMENSIONS:return 'DOMAIN_SCOPE'
    if k in MATH_DIMENSIONS:return 'SYMBOLIC_PREMISE'
    if k in RIGHTS_DIMENSIONS:return 'RIGHTS_CONTEXT_NOT_AUTHORIZATION'
    if k in PROVENANCE_DIMENSIONS:return 'PROVENANCE'
    return 'METHOD_OR_INDEPENDENT_OBSERVATION'
PARTITIONS={
 'K13-CL-LA11@1':[
    {'part':'script_vs_language','languages':['my'],'role':'SCRIPT_SPECIFIC_REFERENCE','scope':'Myanmar script; other languages require own mapping'},
    {'part':'unicode_scope','languages':['my'],'role':'MODERN_BURMESE_TABLE_REFERENCE','scope':'Unicode17 table only modern Burmese'},
    {'part':'reversible_text_layers','languages':['my','zh','en','ja'],'role':'GENERAL_REPRESENTATION_PROPOSAL','scope':'separate original, normalized, display, transcription and span identities'},
    {'part':'dictionary_identity','languages':['my','zh','en','ja'],'role':'LANGUAGE_SPECIFIC_METHOD_PROPOSAL','scope':'language/dialect/dictionary/version required'}],
 'K13-CL-LA13@1':[
    {'part':'melody_direction_fixture','languages':['my','zh','en','ja'],'role':'SYMBOLIC_EXAMPLE','scope':'finite note directions only'},
    {'part':'language_tone_descriptors','languages':['my','zh','en','ja'],'role':'LANGUAGE_SPECIFIC_PROPOSAL','scope':'language-specific surface tone/prosody; not universal tone'},
    {'part':'english_chinese_study_scope','languages':['en','zh'],'role':'REPORTED_RESEARCH_COMPARATIVE','scope':'S556 English/Chinese only'},
    {'part':'candidate_only_metric','languages':['my','zh','en','ja'],'role':'METHOD_PROPOSAL','scope':'independent intelligibility required; MY historical background not general evidence'}],
 'K13-CL-LA03@1':[
    {'part':'lexical_melody_risk','languages':['my','zh','en','ja'],'role':'LANGUAGE_SPECIFIC_PROPOSAL','scope':'risk only, not universal observed effect'},
    {'part':'garfias_historical_observation','languages':['my'],'role':'HISTORICAL_COMPARATIVE','scope':'1981 specific tradition and repertoire'},
    {'part':'candidate_duration_example','languages':['my'],'role':'SYNTHETIC_EXAMPLE','scope':'hypothetical example only'}],
 'K16-CL-MU22@1':[
    {'part':'harp_mapping_example','languages':['my'],'role':'HISTORICAL_COMPARATIVE','scope':'specific instrument/repertoire'},
    {'part':'athan_context','languages':['my'],'role':'UNVERIFIED_SOURCE_CLUE','scope':'S585 not qualified for concrete term meaning'},
    {'part':'non_equivalence_guard','languages':['my','zh','en','ja'],'role':'REPRESENTATION_PROPOSAL','scope':'approximate mapping not native identity'}]
}
def annotate(ref,c):
    role,dimensions=CONTRACTS[ref]
    # Candidate input types have deterministic presence predicates only; unsupported
    # inputs are not inferred. Reference dimensions are independent reviewer conditions.
    inputs=[{'kind':k,'predicate':'VALIDATED_CANDIDATE_PRESENT','tool':TOOLS.get(k,(None,None))[0],
             'resource':TOOLS.get(k,(None,None))[1],'implementation':'CANDIDATE_PROXY_AVAILABLE' if k in TOOLS else 'UNIMPLEMENTED_OR_EXTERNAL_REFERENCE','required_for':'TARGET_VERIFICATION','unknown':'DEFER_OR_REQUEST_REFERENCE'}
            for k in c['semantic']['candidate_inputs']]
    return {'role':role,'candidate_inputs':inputs,'reference_dimensions':[{'kind':k,'predicate':'INDEPENDENT_DIMENSION_REVIEW','category':('PROVENANCE' if ref=='K15-CL-GV07@1' and k=='project' else dimension_kind(k)),'required_for':'ADVISORY_TARGET_VERIFICATION','unknown':'INSUFFICIENT_EVIDENCE'} for k in dimensions],
      'scope_gate':'LANGUAGE_AND_ORIGINAL_CLOSURE','effective_scope':c['scope'],'candidate_partitions':PARTITIONS.get(ref,[]),'partition_status':'PROPOSED_NOT_ADOPTED','collection_gate':'EXPLICIT_BOUNDED_METHOD_AND_STAGE_PREREQUISITES',
      'sufficient_for_fact':False,'execution_authority':'NONE',
      'proposed_edges':[{'to':e['to'],'role':EDGE_ROLES[ref,e['to']],'effective':'REQUIRED_UNCHANGED'} for e in c['required_edges']]}
def advice(contract,found,mode,backends,observed=(),language=None):
    out=[]
    for p in contract['candidate_inputs']:
        from .targets import present
        if present(found,p['kind'],mode,backends,language):continue
        tool=p['tool'];resource=p['resource']
        enabled=tool is not None and (resource=='cpu' or mode=='gpu') and (tool!='asr' or bool(backends))
        already_measured=tool in observed or tool=='asr' and any(n.startswith('asr_') for n in observed)
        route='REQUEST_BOUNDED_MEASUREMENT' if enabled and not already_measured else 'REVIEW_EMPTY_CANDIDATE_OR_REQUEST_REFERENCE' if enabled else 'DEFER_UNAVAILABLE_OR_REQUEST_INDEPENDENT_REFERENCE'
        out.append({'input':p['kind'],'tool':tool,'route':route,'dispatch_authorized':False})
    return out
def compute_cents(ref,inputs):
    """Explicit deterministic symbolic calculation; does not mark observation as true."""
    def finite(x):return type(x) in (int,float) and math.isfinite(x)
    if ref=='K01-CL-02-04-01@1':
        if set(inputs)!={'f1','f2','unit'} or inputs['unit'] not in ('Hz','kHz','MHz') or not all(finite(inputs[k]) and inputs[k]>0 for k in ('f1','f2')):raise ValueError('frequency premise')
        result=1200*(math.log2(inputs['f2'])-math.log2(inputs['f1']))
    elif ref=='K01-CL-02-04-02@1':
        if set(inputs)!={'f1','cents','unit'} or inputs['unit'] not in ('Hz','kHz','MHz') or not finite(inputs['f1']) or inputs['f1']<=0 or not finite(inputs['cents']):raise ValueError('inverse premise')
        try:result=2**(math.log2(inputs['f1'])+inputs['cents']/1200)
        except OverflowError:raise ValueError('inverse range') from None
        if not finite(result) or result<=0:raise ValueError('inverse range')
    else:raise ValueError('unsupported symbolic method')
    return {'status':'SYMBOLIC_RESULT_ONLY','value':result,'acceptedClaims':0,'dispatch_authorized':False}

def decide(claim,found,mode,backends,scope_state,observed=(),language=None):
    c=claim['semantic']['typed_contract'];role=c['role']
    pending=advice(c,found,mode,backends,observed,language)
    if scope_state=='NOT_APPLICABLE':route='OUT_OF_SCOPE';pending=[]
    elif claim['scope']['usage']=='COMPARATIVE_REFERENCE_ONLY' or role in ('COMPARATIVE_CASE','REPORTED_RESEARCH'):
        route='COMPARATIVE_CONTEXT_ONLY';pending=[]
    elif role=='DEFINITION':
        route='SYMBOLIC_PREMISE_REVIEW_ONLY'
    elif pending:
        route='NEED_CANDIDATE_INPUTS'
    else:
        route='NEED_INDEPENDENT_REFERENCE'
    from .targets import evaluate
    language=language or claim['scope']['languages'][0]
    return {'route':route,'role':role,'target_decisions':{g:evaluate(claim,g,found,language,scope_state,mode,backends) for g in ('COLLECT_CANDIDATE','VERIFY_TARGET','SYMBOLIC','CHECK_AUTHORIZATION')},'supplemental_actions':pending,'reference_dimensions':[dict(x,state='INDEPENDENT_REVIEW_REQUIRED') for x in c['reference_dimensions']],
        'execution_authority':'NONE','fact_admission':'NONE','candidate_collection_is_verification':False,'dependency_review':[dict(e,verification_route='PROPOSED_EDGE_ROLE_REQUIRES_REVIEW' if e['role']!='NECESSARY_METRIC_PREMISE' else 'REQUIRED_METRIC_REFERENCE') for e in c['proposed_edges']]}
