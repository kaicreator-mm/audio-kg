"""R49 compact authority transport shadow prototype; never a live gate.

Only a designated controller may derive an authoritative projection in a future
reviewed atomic commit. This module cannot authorize or render anything.
"""
import json
import re
from .r49_candidate_gate import blob, need

SCHEMA='R49_LIVE_AUTHORITY_SHADOW_V1'
MODE='SHADOW_ONLY_NO_EXECUTION'
TRANSITION_FIELDS=('state','dispatch_enabled','initial_cohort','owner_scope',
    'b01_actual_route_qualification','scalar_residual_route_activation',
    'bounded_transient_treatment','source_route_grants')
ACTIVATION_FIELDS=('state','version','design_review','implementation_review','slot')
QUALIFICATION_FIELDS=('state','version','independent_review','rows')
MAX_SHADOW_BYTES=256*1024


def _pick(obj,fields):
    need(type(obj) is dict,'PROJECTION_OBJECT')
    return {k:obj[k] for k in fields if k in obj}


def project(full_raw):
    """Deterministic derivation; retain every grant, pending claim and qualified row."""
    full=json.loads(full_raw)
    t=_pick(full['r49_successor_transition'],TRANSITION_FIELDS)
    for k in ('scalar_residual_route_activation','bounded_transient_treatment'):
        if k in t:t[k]=_pick(t[k],ACTIVATION_FIELDS)
    if 'b01_actual_route_qualification' in t:
        t['b01_actual_route_qualification']=_pick(t['b01_actual_route_qualification'],QUALIFICATION_FIELDS)
    ledger=dict(generation=full['generation'],state=full['state'],
        r49_successor_transition=t,
        concurrency=dict(pending_claims=full['concurrency']['pending_claims']))
    return dict(schema=SCHEMA,mode=MODE,full_ledger_blob=blob(full_raw),ledger=ledger)


def _oid(x):
    return type(x) is str and re.fullmatch('[0-9a-f]{40}',x) is not None


def decode_shadow(response):
    """Verify same-commit Git object transport; does NOT prove trusted derivation."""
    need(type(response) is dict and not response.get('errors'),'GRAPHQL_ERRORS')
    repo=response['data']['repository'];full=repo['full'];shadow=repo['shadow']
    need(_oid(full['oid']) and _oid(shadow['oid']),'OBJECT_ID')
    need(type(full['byteSize']) is int and full['byteSize']>0,'FULL_BLOB_SIZE')
    need(shadow['isTruncated'] is False and type(shadow['text']) is str,'SHADOW_TRUNCATED')
    raw=shadow['text'].encode('utf-8')
    need(type(shadow['byteSize']) is int and len(raw)==shadow['byteSize'] and 0<len(raw)<=MAX_SHADOW_BYTES,'SHADOW_SIZE')
    need(blob(raw)==shadow['oid'],'SHADOW_BLOB')
    doc=json.loads(raw)
    need(type(doc) is dict and set(doc)=={'schema','mode','full_ledger_blob','ledger'} and doc['schema']==SCHEMA and doc['mode']==MODE,'SHADOW_SCHEMA')
    need(doc['full_ledger_blob']==full['oid'],'STALE_PROJECTION')
    need(type(doc['ledger']) is dict,'SHADOW_LEDGER')
    return doc


def validate_derivation(full_raw,doc):
    """Writer/readback check, not a substitute for same-ref CAS."""
    # JSON types are significant: Python equality conflates True, 1 and 1.0.
    def canonical(obj):
        return json.dumps(obj,sort_keys=True,separators=(',',':'),
            ensure_ascii=True,allow_nan=False).encode('utf-8')
    need(canonical(doc)==canonical(project(full_raw)),'PROJECTION_DERIVATION')
    return dict(state='SHADOW_VERIFIED',execution_authority=False)


# Separate live schema. Shadow documents are never admissible here.
LIVE_SCHEMA='R49_LIVE_AUTHORITY_V1'
LIVE_MODE='CONTROLLER_DERIVED'
LIVE_PATH='docs/architecture/v020/v02/r4.6/implementation/R49-AUTHORITY-LIVE.json'
LIVE_ACTIVATION='r49_compact_transport'
LIVE_QUERY='query($full:String!,$shadow:String!){repository(owner:"kaicreator-mm",name:"audio-kg"){full:object(expression:$full){... on Blob{oid byteSize}} shadow:object(expression:$shadow){... on Blob{oid byteSize text isTruncated}}}}'


def strict_json(raw):
    """Reject duplicate keys and nonfinite numeric values at live boundaries."""
    import math
    need(type(raw) is bytes,'JSON_BYTES')
    def pairs(items):
        out={}
        for k,v in items:
            need(k not in out,'DUPLICATE_JSON_KEY')
            out[k]=v
        return out
    def invalid(_):raise ValueError('NONFINITE_JSON')
    def finite(s):
        v=float(s);need(math.isfinite(v),'NONFINITE_JSON')
        return v
    return json.loads(raw.decode('utf-8'),object_pairs_hook=pairs,
        parse_constant=invalid,parse_float=finite)


def _activation(a,version):
    need(type(a) is dict and set(a)=={'state','schema','version','writer_review'},'TRANSPORT_ACTIVATION')
    need(a['state']=='ACTIVE_COMPACT_R49' and a['schema']==LIVE_SCHEMA and _oid(version)
        and a['version']==version and type(a['writer_review']) is str
        and bool(re.fullmatch(r'592/[0-9]+',a['writer_review'])),'TRANSPORT_ACTIVATION')
    return a


def project_live(full_raw):
    """Only the designated atomic controller writer may publish this projection."""
    full=strict_json(full_raw)
    a=full[LIVE_ACTIVATION]
    _activation(a,a['version'])
    doc=project(full_raw)
    doc.update(schema=LIVE_SCHEMA,mode=LIVE_MODE,activation=a)
    return doc


def canonical_live(doc):
    return json.dumps(doc,sort_keys=True,separators=(',',':'),
        ensure_ascii=True,allow_nan=False).encode('utf-8')


def decode_live(response,version):
    """Same-commit object binding; caller authenticates exact control ref."""
    need(type(response) is dict and not response.get('errors'),'GRAPHQL_ERRORS')
    repo=response['data']['repository'];full=repo['full'];part=repo['shadow']
    need(_oid(full['oid']) and _oid(part['oid']),'OBJECT_ID')
    need(type(full['byteSize']) is int and full['byteSize']>0,'FULL_BLOB_SIZE')
    need(part['isTruncated'] is False and type(part['text']) is str,'LIVE_TRUNCATED')
    raw=part['text'].encode('utf-8')
    need(type(part['byteSize']) is int and len(raw)==part['byteSize'] and 0<len(raw)<=MAX_SHADOW_BYTES,'LIVE_SIZE')
    need(blob(raw)==part['oid'],'LIVE_BLOB')
    doc=strict_json(raw)
    need(type(doc) is dict and set(doc)=={'schema','mode','full_ledger_blob','ledger','activation'}
        and doc['schema']==LIVE_SCHEMA and doc['mode']==LIVE_MODE,'LIVE_SCHEMA')
    need(doc['full_ledger_blob']==full['oid'],'STALE_PROJECTION')
    _activation(doc['activation'],version)
    need(type(doc['ledger']) is dict,'LIVE_LEDGER')
    return doc
