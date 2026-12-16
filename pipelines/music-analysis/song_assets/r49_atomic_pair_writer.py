"""Controller-side atomic pair preparation and publication.

Shadow-only migration rehearsal; not imported by live gate. The trusted adapter
must supply the repository's non-force, expected-head CAS operation. Ordinary
REST ref PATCH without an expected-head lease is NOT a conforming adapter.
"""
import json
import math
import re
from .r49_candidate_gate import LEDGER, blob, need
from .r49_authority_projection import project, validate_derivation

SHADOW=LEDGER.rsplit('/',1)[0]+'/R49-AUTHORITY-SHADOW.json'


def _strict_json(raw):
    need(type(raw) is bytes,'LEDGER_BYTES')
    def pairs(items):
        result={}
        for k,v in items:
            need(k not in result,'DUPLICATE_JSON_KEY')
            result[k]=v
        return result
    def nonfinite(_):
        raise ValueError('NONFINITE_JSON')
    def finite_float(s):
        v=float(s);need(math.isfinite(v),'NONFINITE_JSON')
        return v
    return json.loads(raw.decode('utf-8'),object_pairs_hook=pairs,
        parse_constant=nonfinite,parse_float=finite_float)


def _oid(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{40}',value) is not None


def prepare_pair(full_raw):
    """Preserve exact full bytes; derive and validate the typed shadow."""
    ledger=_strict_json(full_raw)
    need(type(ledger) is dict,'LEDGER_OBJECT')
    # This implementation is for the terminal R49 shadow migration only.
    need(ledger['concurrency']['pending_claims']==[],'PENDING_CLAIMS')
    grants=ledger['r49_successor_transition']['source_route_grants']
    need(type(grants) is list and all(z['state']=='CONSUMED' and
        type(z['remaining_candidates']) is int and z['remaining_candidates']==0
        for z in grants),'ACTIVE_GRANTS')
    doc=project(full_raw)
    validate_derivation(full_raw,doc)
    shadow=json.dumps(doc,sort_keys=True,separators=(',',':'),
        ensure_ascii=True,allow_nan=False).encode('utf-8')
    return dict(full_blob=blob(full_raw),shadow_blob=blob(shadow),
        tree_elements=[dict(path=LEDGER,mode='100644',type='blob',content=full_raw.decode('utf-8')),
            dict(path=SHADOW,mode='100644',type='blob',content=shadow.decode('utf-8'))])


def verify_readback(full_raw,shadow_raw,plan):
    need(blob(full_raw)==plan['full_blob'] and blob(shadow_raw)==plan['shadow_blob'],'PAIR_READBACK_BLOB')
    _strict_json(full_raw);doc=_strict_json(shadow_raw)
    validate_derivation(full_raw,doc)
    return dict(state='SHADOW_PAIR_VERIFIED',execution_authority=False)


def publish_shadow_pair(adapter,branch,expected_head,full_raw,message):
    """One immutable tree/commit + expected-head CAS via trusted adapter.

    adapter.ref(branch)->sha; tree(commit)->tree sha;
    create_tree(base_tree,entries)->sha; create_commit(parent,tree,message)->sha;
    read_blob(commit,path)->bytes; cas(branch,expected,new,force=False)->True.
    Only experiment/* branches may be used in this shadow implementation.
    A post-CAS readback failure is not retried or silently rolled back.
    """
    need(type(branch) is str and branch.startswith('experiment/'),'SHADOW_BRANCH_ONLY')
    need(_oid(expected_head) and adapter.ref(branch)==expected_head,'REF_DRIFT')
    plan=prepare_pair(full_raw)
    # The shadow experiment must preserve all actual authority content.
    current=adapter.read_blob(expected_head,LEDGER)
    current_plan=prepare_pair(current)
    need(json.dumps(_strict_json(current),sort_keys=True,separators=(',',':'),allow_nan=False)==
        json.dumps(_strict_json(full_raw),sort_keys=True,separators=(',',':'),allow_nan=False),'SHADOW_MUTATION')
    base=adapter.tree(expected_head);need(_oid(base),'TREE_ID')
    tree=adapter.create_tree(base,plan['tree_elements']);need(_oid(tree),'TREE_ID')
    commit=adapter.create_commit(expected_head,tree,message);need(_oid(commit),'COMMIT_ID')
    verify_readback(adapter.read_blob(commit,LEDGER),adapter.read_blob(commit,SHADOW),plan)
    need(adapter.cas(branch,expected_head,commit,force=False) is True,'CAS_REJECTED')
    need(adapter.ref(branch)==commit,'REF_READBACK')
    verify_readback(adapter.read_blob(commit,LEDGER),adapter.read_blob(commit,SHADOW),plan)
    return dict(state='SHADOW_PAIR_PUBLISHED',commit=commit,full_blob=plan['full_blob'],
        shadow_blob=plan['shadow_blob'],execution_authority=False)
