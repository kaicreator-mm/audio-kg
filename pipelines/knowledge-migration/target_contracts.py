"""Review-only target selection; distinct evidence categories and explicit use scope."""
import re
from pathlib import Path
HERE=Path(__file__).resolve().parent
SOURCE={'source_locator','source_quality','record_authenticity','source_scope_match','label_source','catalog_source','source_identity','policy_source','scope_and_change_record','catalog_locator','date_qualification','source_reliability','coverage_boundary','dating_uncertainty','method_record','model_disagreement','permission_scope','access_conditions'}
PREMISE={'unicode_version','canonical_equivalence','logical_order','dictionary_version','syllable_definition','word_boundary','tempo_unit','timebase_match','positive_tempo','positive_note_durations','rest_and_melisma_mapping','artifact_versions','version_dependency','participant_vs_response_identity','denominator_validity','listener_response_denominator','line_identity','syllable_unit','metric_convention','nonempty_union','positive_comparable_denominators','nonnegative_syllable_counts','denominator_and_assistance','metric_direction','comparable_metrics','positive_denominator','classification_rule','axis_consistency','sampling_unit','candidate_syllable_duration','no_speech_transfer'}
NUMERIC={'positive_tempo','positive_note_durations','denominator_validity','listener_response_denominator','nonempty_union','positive_comparable_denominators','nonnegative_syllable_counts','positive_denominator','candidate_syllable_duration'}
NORMATIVE={'unicode_version','canonical_equivalence','logical_order','dictionary_version','syllable_definition','word_boundary','metric_convention','classification_rule','no_speech_transfer'}
PREMISE_DETAILS={
 'canonical_equivalence':'Check declared Unicode normalization equivalence; not lexical identity or audible pronunciation.',
 'logical_order':'Preserve logical codepoint order separately from visual rendering.',
 'positive_tempo':'Tempo must be finite and positive under the declared tempo unit.',
 'positive_note_durations':'Each represented note duration must be finite and positive; rests tracked separately.',
 'timebase_match':'Tempo, beat durations and seconds refer to the same declared timebase.',
 'nonempty_union':'Rhyme-edge union must be nonempty; otherwise N/A or separately declared convention.',
 'positive_comparable_denominators':'Both syllable counts used as denominators must be positive, known and in comparable units; otherwise N/A or UNKNOWN.',
 'nonnegative_syllable_counts':'Counts must be nonnegative integers on the declared syllable unit; metric denominator constraints remain separate.',
 'denominator_validity':'Denominator must identify the actual sample or task response population; zero or missing denominator yields UNKNOWN.',
 'positive_denominator':'Actual tested sample count must be positive; zero or missing count cannot imply zero quality.',
 'listener_response_denominator':'Distinguish response count from participant count; no substitution.',
 'no_speech_transfer':'No direct transfer of speech or other modality results to singing quality.',
}
INTENT={'rewrite_permission','new_creation_permission','adaptation_permission'}
AUTH_SCOPE=('authorization_subject','authorization_material','authorization_operator','authorization_use','authorization_time','authorization_scope')
KINDS={'PREMISE','SOURCE','VERIFY','INTENT','AUTHORITY'}
PHASES={'DOMAIN_SCOPE':'TARGET_SCOPE','REPRESENTATION_OR_NUMERIC_PREMISE':'TARGET_PREMISE','SOURCE_PROVENANCE':'SOURCE_REVIEW','INDEPENDENT_REFERENCE':'TARGET_VERIFICATION','TASK_INTENT':'TASK_CHANGE_ONLY','AUTHORITY':'RESTRICTED_USE_ONLY','AUTHORITY_SCOPE':'RESTRICTED_USE_SCOPE'}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def token(x):return isinstance(x,str) and re.fullmatch('[a-z][a-z0-9_]*',x) is not None
def registry(path=HERE/'concepts.tsv'):
    d={}
    for l in path.read_text().splitlines():
        if not l or l.startswith('#'):continue
        k,v=l.split('|');need(token(k) and k not in d and len(v.strip())>=20,'concept registration');d[k]=v
    need(bool(d),'empty registry');return d
def variant_rows(path=HERE/'w1-variants.tsv'):
    rows={}
    for l in path.read_text().splitlines():
        if not l or l.startswith('#'):continue
        i,s=l.split('|');need(i not in rows,'duplicate variant row')
        d={}
        for part in s.split(';'):
            name,body=part.split('=');kind,req=body.split(':');req=req.split(',')
            need(token(name) and name not in d and name!='source_provenance' and kind in KINDS and all(x=='@scope' or token(x) for x in req) and len(set(req))==len(req),'invalid variant')
            d[name]=(kind,req)
        need(len(d)>=2,'composite target variants required');rows[i]=d
    return rows
def contract(i,sc,rs,auth,variants):
    original=sc+rs+auth
    need(len(set(original))==len(original),'cross-category condition conflict: '+i)
    need(not set(original)&set(AUTH_SCOPE),'reserved authority condition')
    cats={}
    for x in sc+rs:
        cats[x]='SOURCE_PROVENANCE' if x in SOURCE else 'REPRESENTATION_OR_NUMERIC_PREMISE' if x in PREMISE else 'DOMAIN_SCOPE' if x in sc else 'INDEPENDENT_REFERENCE'
    for x in auth:cats[x]='TASK_INTENT' if i.startswith('K13-') and x in INTENT else 'AUTHORITY'
    for x in ('source_locator','source_quality'):cats[x]='SOURCE_PROVENANCE'
    sources=['source_locator','source_quality']
    specs={'source_provenance':{'kind':'SOURCE','required_conditions':sources,'requested_use':None}}
    for n,(kind,req) in variants.items():
        expanded=set(x for x in req if x!='@scope')
        if '@scope' in req:expanded.update(sc)
        need(expanded and expanded<=set(cats),'unknown variant requirement: '+i+' '+n+' '+str(expanded-set(cats)))
        if kind=='SOURCE':
            need(not any(cats[x] in ('INDEPENDENT_REFERENCE','TASK_INTENT','AUTHORITY') for x in expanded),'source review conflates independent evidence or authority: '+i+' '+n)
            expanded.update(sources)
        elif kind=='AUTHORITY':
            need(any(cats[x]=='AUTHORITY' for x in expanded) and not any(cats[x]=='TASK_INTENT' for x in expanded),'authority variant has no use-specific permission')
            for x in AUTH_SCOPE:cats[x]='AUTHORITY_SCOPE'
            expanded.update(AUTH_SCOPE)
        elif kind=='INTENT':
            need(any(cats[x]=='TASK_INTENT' for x in expanded) and not any(cats[x]=='AUTHORITY' for x in expanded),'task intent cannot be authority')
        else:
            need(not any(cats[x] in ('AUTHORITY','TASK_INTENT','AUTHORITY_SCOPE') for x in expanded),'permission/intent required by ordinary verification')
        specs[n]={'kind':kind,'required_conditions':sorted(expanded),'requested_use':n if kind=='AUTHORITY' else None}
    used={k for v in specs.values() for k in v['required_conditions']}
    need(used==set(cats),'uncovered conditions: '+i+' '+str(set(cats)-used))
    conditions=[{'kind':x,'category':cat,'phase':PHASES[cat],'state':'UNKNOWN','implementation':'EXTERNAL_OR_UNIMPLEMENTED','required_for':sorted(n for n,v in specs.items() if x in v['required_conditions'])} for x,cat in sorted(cats.items())]
    for condition in conditions:
        k=condition['kind'];category=condition['category']
        if category=='REPRESENTATION_OR_NUMERIC_PREMISE':
            condition['premise_kind']='NUMERIC' if k in NUMERIC else 'NORMATIVE' if k in NORMATIVE else 'REPRESENTATION'
            condition['premise_definition']=PREMISE_DETAILS.get(k,'Explicit '+k.replace('_',' ')+' in the declared representation or metric; not an independent measurement.')
        if category=='SOURCE_PROVENANCE':
            condition['evidence_boundary']='CITED_RECORD_SCOPE_ONLY_NOT_INDEPENDENT_OBSERVATION'
        if category=='AUTHORITY_SCOPE':
            condition['evidence_boundary']='USE_SPECIFIC_SUBJECT_MATERIAL_OPERATOR_TIME_SCOPE_REQUIRED'
    return conditions,specs
def evaluate(mapping,variant):
    """Describe actual selected obligations. No supplied evidence is accepted here."""
    need(mapping['mapping_origin']=='W1_PROPOSED','pilot uses exact R10 goal contract')
    specs=mapping['target_variants'];need(isinstance(variant,str) and variant in specs,'unknown target variant')
    spec=specs[variant];required=set(spec['required_conditions'])
    return {'variant':variant,'goal_kind':spec['kind'],'requested_use':spec['requested_use'],
      'conditions':[dict(c,required=c['kind'] in required,selected_state='REQUIRED_UNKNOWN' if c['kind'] in required else 'NOT_REQUIRED_FOR_SELECTED_TARGET') for c in mapping['conditions']],
      'status':'REVIEW_ONLY_UNVERIFIED','dispatch_authorized':False,'rights_authorized':False,'acceptedClaims':0}
