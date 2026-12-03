"""Evidence-to-knowledge chain contract (#209 R9): an extension layer over the
existing knowledge_consumption candidate task binding, not a second admission
system. The existing binding keys (content/plan/context/stage/payload/profile)
and `paired_contracts.candidate_task` are reused unchanged as the evidence
identity; this module only adds the levels a record may occupy and the states
it may carry. Nothing here admits knowledge: every record stays
authority=NOT_ADMITTED and acceptedClaims=0 until the independent gate.

Levels (never conflated, never skipped):
  ALGORITHM_OUTPUT -> CANDIDATE_OBSERVATION -> VERIFIED_EVENT
                   -> SONG_INTERPRETATION -> CROSS_SONG_REGULARITY
States: SUPPORTED, CONFLICTING, COUNTEREXAMPLE, UNKNOWN, NOT_APPLICABLE.
"""
import hashlib,json
from paired_contracts import check,digest as is_digest
LEVELS=('ALGORITHM_OUTPUT','CANDIDATE_OBSERVATION','VERIFIED_EVENT','SONG_INTERPRETATION','CROSS_SONG_REGULARITY')
STATES=('SUPPORTED','CONFLICTING','COUNTEREXAMPLE','UNKNOWN','NOT_APPLICABLE')
REFERENCE_KINDS=('INDEPENDENT_HUMAN_REFERENCE','CALIBRATED_MEASUREMENT','VERIFIED_LISTENING')
BINDING_KEYS={'content_sha','plan','context_identity','stage_identity','payload_sha256','profile_sha256'}
REFERENCE_SCOPE_KEYS={'kind','unit','content_sha','clip_sha256','manifest_sha256','mapping_sha256','interval_ms'}
def canon(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def digest(x):return hashlib.sha256(canon(x)).hexdigest()
def binding(b):
    check(isinstance(b,dict) and set(b)==BINDING_KEYS and all(is_digest(v) for v in b.values()),'exact evidence binding');return {k:b[k] for k in sorted(b)}
def reference_scope(value,content_sha):
    """Validate the frozen 20 s blind-unit mapping supplied by the caller.

    The caller must resolve this record from the pinned private unit mapping,
    clip manifest and clip-byte receipt before calling observe(). This helper
    checks exact identity/scope consistency; it does not authenticate those
    private receipts or establish reference truth.
    """
    check(isinstance(value,dict) and set(value)==REFERENCE_SCOPE_KEYS,'reference scope shape')
    check(value['kind']=='BLIND_CLIP_INTERVAL' and value['content_sha']==content_sha,'reference scope content/kind')
    check(all(is_digest(value[k]) for k in ('unit','content_sha','clip_sha256','manifest_sha256','mapping_sha256')),'reference scope hashes')
    interval=value['interval_ms']
    check(isinstance(interval,(list,tuple)) and len(interval)==2,'reference scope interval shape')
    a,b=interval
    check(type(a) is int and type(b) is int and 0<=a<b and b-a==20000,'reference scope must be one exact 20 s blind unit')
    return {'kind':'BLIND_CLIP_INTERVAL','unit':value['unit'],'content_sha':value['content_sha'],'clip_sha256':value['clip_sha256'],'manifest_sha256':value['manifest_sha256'],'mapping_sha256':value['mapping_sha256'],'interval_ms':[a,b]}
def base(level,**fields):return {'format':'evidence-chain/1','level':level,'authority':'NOT_ADMITTED','acceptedClaims':0}|fields
def algorithm_output(b,stage,raw_sha256):
    """Level 1: what a decoder/measurement emitted. Not an observation yet."""
    check(isinstance(stage,str) and bool(stage) and is_digest(raw_sha256),'algorithm output identity')
    return base('ALGORITHM_OUTPUT',binding=binding(b),stage=stage,raw_output_sha256=raw_sha256,state='UNKNOWN',reference=None,scope=None)
def observe(task,scope):
    """Level 2: bind a candidate task to one exact frozen blind-reference unit."""
    check(isinstance(task,dict) and task.get('authority')=='NOT_ADMITTED' and task.get('acceptedClaims')==0 and task.get('reference_receipt') is None and task.get('proposition') is None and task.get('candidate_route') in ('RUN_BOUNDED_CANDIDATE','DEFERRED_MISSING_CANDIDATE_INPUT'),'candidate task only')
    b=binding({k:task[k] for k in BINDING_KEYS})
    s=reference_scope(scope,b['content_sha'])
    return base('CANDIDATE_OBSERVATION',binding=b,stage=task['stage'],state='UNKNOWN',reference=None,scope=s)
def verify(observation,reference):
    """Level 3: verify only against the exact unit, clip bytes and source interval
    already bound to the observation. A same-song but different clip/interval
    is not an applicable reference. This remains structural, not receipt
    authentication or reference truth.
    """
    check(observation.get('level')=='CANDIDATE_OBSERVATION','level order: verify observations only')
    bound=reference_scope(observation.get('scope'),observation['binding']['content_sha'])
    keys={'kind','receipt_sha256','source','content_sha','unit','clip_sha256','manifest_sha256','mapping_sha256','interval_ms','independent_of_predictions','derived_from_model','applicability'}
    check(isinstance(reference,dict) and set(reference)==keys,'reference shape')
    check(reference['kind'] in REFERENCE_KINDS and is_digest(reference['receipt_sha256']) and isinstance(reference['source'],str) and bool(reference['source'].strip()),'reference identity')
    check(reference['derived_from_model'] is False and reference['independent_of_predictions'] is True,'reference independence')
    check(reference['content_sha']==bound['content_sha'],'reference content binding')
    check(all(reference[k]==bound[k] for k in ('unit','clip_sha256','manifest_sha256','mapping_sha256','interval_ms')),'reference unit/clip/manifest/interval must exactly match observation')
    check(reference['applicability'] in ('APPLICABLE','NOT_APPLICABLE','UNCERTAIN'),'applicability state')
    state={'NOT_APPLICABLE':'NOT_APPLICABLE','UNCERTAIN':'UNKNOWN','APPLICABLE':'SUPPORTED'}[reference['applicability']]
    return observation|{'level':'VERIFIED_EVENT','state':state,'reference':{'kind':reference['kind'],'receipt_sha256':reference['receipt_sha256'],'source':reference['source'],'unit':bound['unit'],'clip_sha256':bound['clip_sha256'],'manifest_sha256':bound['manifest_sha256'],'mapping_sha256':bound['mapping_sha256'],'interval_ms':bound['interval_ms']},'scope':bound}
def contradict(event,statement):
    """Structural research polarity, not authenticated truth."""
    check(event.get('level')=='VERIFIED_EVENT' and event.get('state')=='SUPPORTED' and event.get('authority')=='NOT_ADMITTED','event only')
    check(isinstance(statement,str) and bool(statement.strip()),'statement')
    return event|{'state':'COUNTEREXAMPLE','contradicted_statement':statement,'parent_event':digest(event)}
def conflict(*events):
    """Verified events of one content that disagree: CONFLICTING, never resolved here."""
    check(len(events)>=2 and all(e.get('level')=='VERIFIED_EVENT' for e in events),'conflict needs verified events')
    check(len({e['binding']['content_sha'] for e in events})==1,'conflict within one content')
    return events[0]|{'state':'CONFLICTING','members':[digest(e) for e in events],'adjudication':None}
def interpret(song_events,statement,counterexamples=()):
    """Level 4: one bounded statement about ONE song from its verified events.
    Never generalizes; counterexamples from the same song stay visible."""
    check(isinstance(statement,str) and bool(statement.strip()) and len(statement)<=2000,'interpretation statement')
    check(isinstance(song_events,list) and bool(song_events) and all(e.get('level')=='VERIFIED_EVENT' for e in song_events),'verified events only')
    songs={e['binding']['content_sha'] for e in song_events};check(len(songs)==1,'one song only')
    check(all(isinstance(c,dict) and c.get('level')=='SONG_INTERPRETATION' and c['content_sha'] in songs for c in counterexamples),'counterexamples belong to the song')
    check(all(e.get('authority')=='NOT_ADMITTED' and e.get('acceptedClaims')==0 and e.get('state') in STATES and (e['state']!='COUNTEREXAMPLE' or e.get('contradicted_statement')==statement) for e in song_events),'event state/scope')
    check(all(c.get('state')=='COUNTEREXAMPLE' and c.get('statement')==statement for c in counterexamples),'counterexample proposition')
    supported=any(e['state']=='SUPPORTED' for e in song_events)
    state='CONFLICTING' if any(e['state']=='CONFLICTING' for e in song_events) else 'COUNTEREXAMPLE' if counterexamples or any(e['state']=='COUNTEREXAMPLE' for e in song_events) else 'UNKNOWN' if not supported or any(e['state']!='SUPPORTED' for e in song_events) else 'SUPPORTED'
    return base('SONG_INTERPRETATION',state=state,content_sha=next(iter(songs)),statement=statement,events=[digest(e) for e in song_events],counterexamples=[digest(c) for c in counterexamples],scope={'kind':'SINGLE_SONG','content_sha':next(iter(songs))})
def generalize(interpretations,applicability,counterexamples=(),min_songs=3):
    """Level 5: a cross-song regularity from single-song interpretations.
    Needs distinct songs, an explicit scope and no counterexample inside it."""
    check(isinstance(applicability,dict) and set(applicability)=={'languages','musical_context','evidence_count'} and isinstance(applicability['languages'],list) and bool(applicability['languages']) and isinstance(applicability['musical_context'],str) and bool(applicability['musical_context'].strip()),'applicability scope')
    check(type(min_songs) is int and min_songs>=2 and isinstance(interpretations,list) and all(i.get('level')=='SONG_INTERPRETATION' for i in interpretations),'interpretations only')
    members=list(interpretations)+list(counterexamples)
    check(bool(interpretations) and all(isinstance(m,dict) and m.get('level')=='SONG_INTERPRETATION' and m.get('authority')=='NOT_ADMITTED' and type(m.get('acceptedClaims')) is int and m['acceptedClaims']==0 and m.get('state') in STATES and is_digest(m.get('content_sha')) and m.get('scope')=={'kind':'SINGLE_SONG','content_sha':m['content_sha']} and isinstance(m.get('events'),list) and bool(m['events']) and all(is_digest(h) for h in m['events']) and isinstance(m.get('counterexamples'),list) and all(is_digest(h) for h in m['counterexamples']) for m in members),'bound member records')
    statement=interpretations[0]['statement']
    check(isinstance(statement,str) and bool(statement.strip()) and all(m.get('statement')==statement for m in members),'same proposition')
    check(all(m['state']=='COUNTEREXAMPLE' for m in counterexamples),'counterexample polarity')
    songs=sorted({m['content_sha'] for m in members})
    supported=sorted({m['content_sha'] for m in members if m['state']=='SUPPORTED' and not m['counterexamples']})
    check(type(applicability['evidence_count']) is int and applicability['evidence_count']==len(supported),'distinct supporting songs')
    check(all(isinstance(v,str) and bool(v.strip()) for v in applicability['languages']),'language scope')
    conflicts=[digest(m) for m in members if m['state']=='CONFLICTING']
    negative=sorted({digest(m) for m in members if m['state']=='COUNTEREXAMPLE' or m['counterexamples']})
    unknown=[digest(m) for m in members if m['state'] in ('UNKNOWN','NOT_APPLICABLE')]
    state='CONFLICTING' if conflicts else 'COUNTEREXAMPLE' if negative else 'UNKNOWN' if unknown or len(supported)<min_songs else 'SUPPORTED'
    return base('CROSS_SONG_REGULARITY',state=state,statement=statement,regularity=None,applicability=json.loads(canon(applicability)),required_songs=min_songs,supporting_song_count=len(supported),underpowered=len(supported)<min_songs,songs=songs,supporting_songs=supported,members=[digest(m) for m in members],counterexamples=negative,conflicts=conflicts,unresolved=unknown)
def admit(record,decision):
    """No authenticated admission path in this research helper.
    Existing knowledge_consumption gate must authenticate reference and
    exact record/statement/scope decision receipts; a digest is not authority."""
    raise ValueError('RESEARCH_ONLY_USE_AUTHENTICATED_KNOWLEDGE_ADMISSION')
def status(record):return {'level':record['level'],'state':record['state'],'authority':record['authority']}
