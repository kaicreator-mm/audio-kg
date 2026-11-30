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
def canon(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def digest(x):return hashlib.sha256(canon(x)).hexdigest()
def binding(b):
    check(isinstance(b,dict) and set(b)==BINDING_KEYS and all(is_digest(v) for v in b.values()),'exact evidence binding');return {k:b[k] for k in sorted(b)}
def base(level,**fields):return {'format':'evidence-chain/1','level':level,'authority':'NOT_ADMITTED','acceptedClaims':0}|fields
def algorithm_output(b,stage,raw_sha256):
    """Level 1: what a decoder/measurement emitted. Not an observation yet."""
    check(isinstance(stage,str) and bool(stage) and is_digest(raw_sha256),'algorithm output identity')
    return base('ALGORITHM_OUTPUT',binding=binding(b),stage=stage,raw_output_sha256=raw_sha256,state='UNKNOWN',reference=None,scope=None)
def observe(task):
    """Level 2: an existing candidate task (already bound, candidate-only)."""
    check(isinstance(task,dict) and task.get('authority')=='NOT_ADMITTED' and task.get('acceptedClaims')==0 and task.get('reference_receipt') is None and task.get('proposition') is None and task.get('candidate_route') in ('RUN_BOUNDED_CANDIDATE','DEFERRED_MISSING_CANDIDATE_INPUT'),'candidate task only')
    return base('CANDIDATE_OBSERVATION',binding=binding({k:task[k] for k in BINDING_KEYS}),stage=task['stage'],state='UNKNOWN',reference=None,scope=None)
def verify(observation,reference):
    """Level 3: an observation becomes a verified event only through an
    independent, hash-pinned reference covering the interval. A reference
    derived from model output can never verify anything."""
    check(observation.get('level')=='CANDIDATE_OBSERVATION','level order: verify observations only')
    check(isinstance(reference,dict) and set(reference)=={'kind','receipt_sha256','source','content_sha','interval_ms','independent_of_predictions','derived_from_model','applicability'},'reference shape')
    check(reference['kind'] in REFERENCE_KINDS and is_digest(reference['receipt_sha256']) and isinstance(reference['source'],str) and bool(reference['source'].strip()),'reference identity')
    check(reference['derived_from_model'] is False and reference['independent_of_predictions'] is True,'reference independence')
    check(reference['content_sha']==observation['binding']['content_sha'],'reference content binding')
    a,b=reference['interval_ms'];check(type(a) is int and type(b) is int and 0<=a<b,'reference interval')
    check(reference['applicability'] in ('APPLICABLE','NOT_APPLICABLE','UNCERTAIN'),'applicability state')
    state={'NOT_APPLICABLE':'NOT_APPLICABLE','UNCERTAIN':'UNKNOWN','APPLICABLE':'SUPPORTED'}[reference['applicability']]
    return observation|{'level':'VERIFIED_EVENT','state':state,'reference':{'kind':reference['kind'],'receipt_sha256':reference['receipt_sha256'],'source':reference['source'],'interval_ms':[a,b]},'scope':{'content_sha':reference['content_sha'],'interval_ms':[a,b]}}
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
    supported=any(e['state']=='SUPPORTED' for e in song_events)
    state='CONFLICTING' if any(e['state']=='CONFLICTING' for e in song_events) else 'COUNTEREXAMPLE' if counterexamples and supported else 'UNKNOWN' if not supported else 'SUPPORTED'
    return base('SONG_INTERPRETATION',state=state,content_sha=next(iter(songs)),statement=statement,events=[digest(e) for e in song_events],counterexamples=[digest(c) for c in counterexamples],scope={'kind':'SINGLE_SONG','content_sha':next(iter(songs))})
def generalize(interpretations,applicability,counterexamples=(),min_songs=3):
    """Level 5: a cross-song regularity from single-song interpretations.
    Needs distinct songs, an explicit scope and no counterexample inside it."""
    check(isinstance(applicability,dict) and set(applicability)=={'languages','musical_context','evidence_count'} and isinstance(applicability['languages'],list) and bool(applicability['languages']) and isinstance(applicability['musical_context'],str) and bool(applicability['musical_context'].strip()),'applicability scope')
    check(type(min_songs) is int and min_songs>=2 and isinstance(interpretations,list) and all(i.get('level')=='SONG_INTERPRETATION' for i in interpretations),'interpretations only')
    songs=sorted({i['content_sha'] for i in interpretations});check(len(songs)>=min_songs,'not enough distinct songs')
    check(applicability['evidence_count']==len(songs),'evidence count equals distinct songs')
    check(all(isinstance(c,dict) and c.get('level')=='SONG_INTERPRETATION' and c.get('state')=='COUNTEREXAMPLE' for c in counterexamples),'counterexamples are single-song interpretations')
    supported=any(i['state']=='SUPPORTED' for i in interpretations)
    state='CONFLICTING' if any(i['state']=='CONFLICTING' for i in interpretations) else 'COUNTEREXAMPLE' if counterexamples and supported else 'UNKNOWN' if not supported else 'SUPPORTED'
    return base('CROSS_SONG_REGULARITY',state=state,statement='see member interpretations',regularity=None,applicability=applicability,songs=songs,members=[digest(i) for i in interpretations],counterexamples=[digest(c) for c in counterexamples])
def admit(record,decision):
    """Only the independent gate may move a record to ADMITTED; it refuses
    anything below a SUPPORTED cross-song regularity or with counterexamples."""
    check(isinstance(decision,dict) and set(decision)=={'gate','review_receipt_sha256','accepted_claims'} and decision['gate']=='INDEPENDENT' and is_digest(decision['review_receipt_sha256']),'independent decision shape')
    check(record.get('level')=='CROSS_SONG_REGULARITY' and record.get('state')=='SUPPORTED' and not record.get('counterexamples'),'admission preconditions')
    return record|{'authority':'ADMITTED','acceptedClaims':decision['accepted_claims']}
def status(record):return {'level':record['level'],'state':record['state'],'authority':record['authority']}
