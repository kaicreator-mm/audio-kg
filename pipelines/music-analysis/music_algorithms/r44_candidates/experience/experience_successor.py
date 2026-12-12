"""EX02/EX09 scoped successor, linked to immutable prior experience and actual local receipt.
Advisory only; no arbitrary receipt ingestion, automatic execution, deletion or quality promotion.
"""
import argparse
import json
from itertools import combinations
from pathlib import Path
from collections import Counter
from experience_index import HERE, read_baseline, current_nodes, compare, advice, digest, sha
from semantic_groups import GROUPS, CROSS
from use_feedback import run, USED, PAIRS, RECIPE

RECEIPT=HERE/'USE-RECEIPT.json'
SUCCESSOR=HERE/'SUCCESSOR.json'

def semantic(b,receipt):
    roles={}
    for line in GROUPS.strip().splitlines():
        unit,family,names=line.split('|')
        for name in names.split():
            matches=[i for i in b['unit_groups'][unit] if i.split('.',1)[1]==name]
            if len(matches)!=1 or matches[0] in roles:raise ValueError('role mapping mismatch')
            roles[matches[0]]=family
    for unit,ids in b['unit_groups'].items():
        if len(ids)==1:roles.setdefault(ids[0],unit)
    if set(roles)!=set(b['nodes']):raise ValueError('role coverage')
    witness={tuple(sorted(x['pair'])):i for i,x in enumerate(receipt['comparisons'])}
    pairs=[]
    for unit,ids in b['unit_groups'].items():
        for a,c in combinations(sorted(ids),2):
            same=roles[a]==roles[c]; k=(a,c)
            item={'pair':[a,c],'unit':unit,'families':[roles[a],roles[c]],'relation':'OVERLAPPING_USE_COMPARE' if same else 'DIFFERENT_CURATED_USE_FAMILY','equivalence':'UNPROVEN','execution_authority':False}
            if k in witness:
                idx=witness[k];item['equivalence']='DISTINCT_OUTPUT_WITNESS_NOT_GLOBAL_PROOF';item['receipt_comparison']=idx
            pairs.append(item)
    if len(pairs)!=660:raise ValueError('same-unit pair coverage')
    return {'candidate_families':roles,'same_unit_pairs':pairs,'cross_unit_review_leads':[{'pair':[a,c],'rationale':reason,'equivalence':'UNPROVEN','execution_authority':False} for a,c,reason in CROSS],'stats':{'candidates':len(roles),'families':len(set((b['nodes'][i]['unit'],f) for i,f in roles.items())),'pairs':len(pairs),'relations':dict(Counter(p['relation'] for p in pairs)),'paired_witnesses':len(witness),'cross_unit_review_leads':len(CROSS),'automatic_removals':0},'scope':'Curated use-family triage for all same-unit pairs; no exhaustive mathematical or cross-unit equivalence proof.'}

def check_receipt(b,r):
    if r['format']!='audio-kg-r44-ex-local-receipt/1' or r['recipe']!=RECIPE or r['scope']!='ACTUAL_LOCAL_SYNTHETIC_DSP_USE_NOT_REAL_SONG' or r['execution_authority'] is not False or r['quality']!='NOT_ASSESSED' or r['baseline_head']!=b['baseline_head'] or r['baseline_sha256']!=sha(HERE/'BASELINE.json') or r['recipe_sha256']!=sha(HERE/'use_feedback.py'):
        raise ValueError('receipt provenance/scope')
    if len(r['rows'])!=12 or set(x['candidate'] for x in r['rows'])!=set(USED) or [x['pair'] for x in r['comparisons']]!=[list(p) for p in PAIRS]:raise ValueError('receipt coverage')
    for x in r['rows']:
        n=b['nodes'][x['candidate']]
        if x['fingerprint']!=n['fingerprint'] or x['source_sha256']!=n['source']['sha256'] or x['execution_authority'] is not False:raise ValueError('receipt source mismatch')

def build(b,r):
    check_receipt(b,r)
    # Each curated supplement points to an actual run and existing rule; no new global EXP IDs.
    specs=[
      ('EXS01',['EXR05'],list(PAIRS[0]),'For an explicitly identified short gap, compare PCHIP and Hermite on the same target/context; do not assume equivalent cubic interpolation.', 'comparisons/0'),
      ('EXS02',['EXR02'],list(PAIRS[1]),'Single-shift versus cycle-spun wavelet must use the same reference and mixture; scale-specific thresholds also differ. Reject a contaminated reference for ordinary use even if a diagnostic run renders.', 'comparisons/1'),
      ('EXS03',['EXR20','EXR28'],list(PAIRS[2]),'Integer-shift agreement is insufficient for fractional-delay equivalence. Include high-frequency analytic reference and measure edge/support separately.', 'comparisons/2'),
      ('EXS04',['EXR14','EXR20'],list(PAIRS[3]),'Choose low-side width when high-side preservation is intended; verify protected high-band side amplitude and mid.', 'comparisons/3'),
      ('EXS05',['EXR18'],[PAIRS[0][0],'p04.explicit_gain_automation'],'After a non-neutral downstream gain, test protected samples against the identically transformed clean target, not the original PCM. Recheck the final peak.', 'composition'),
      ('EXS06',['EXR02'],[PAIRS[1][1]],'A successful render with contradicted reference facts is not quality evidence. Preserve the contaminated-reference control; do not auto-select this result.', 'rows/5'),
    ]
    rows=[]; fingerprints={};rule_ids={q['id'] for q in b['rules']}
    for ident,rules,subjects,guidance,locator in specs:
        if not set(rules)<=rule_ids:raise ValueError('unknown predecessor rule')
        item={'id':ident,'predecessor_rules':rules,'subjects':subjects,'guidance':guidance,'receipt_pointer':locator,'receipt_sha256':sha(RECEIPT),'scope':'SYNTHETIC_USE_SCOPED_NOT_REAL_SONG_OR_ADOPTION','execution_authority':False,'quality':'NOT_ASSESSED'}
        fp=digest(item);key=(tuple(rules),tuple(subjects),locator)
        if key in fingerprints:raise ValueError('duplicate feedback identity')
        fingerprints[key]=fp;rows.append(item)
    return {'format':'audio-kg-r44-ex-feedback-successor/1','baseline_sha256':sha(HERE/'BASELINE.json'),'receipt_sha256':sha(RECEIPT),'curation_pins':{p:sha(HERE/p) for p in ('semantic_groups.py','use_feedback.py','experience_successor.py')},'semantic':semantic(b,r),'reviewed_local_supplements':rows,'scope':'SCOPED_LOCAL_SYNTHETIC_FEEDBACK_ONLY','execution_authority':False,'quality':'NOT_ASSESSED','automatic_rule_replacement':False}

def load():
    b=read_baseline();r=json.loads(RECEIPT.read_text());s=json.loads(SUCCESSOR.read_text())
    if s!=build(b,r):raise ValueError('successor mismatch; preserve original, review new successor')
    return b,r,s

def query(b,s,live,unit,facts,candidate=None):
    result=advice(b,live,unit,facts,candidate)
    delta=compare(b,live);stale=set(delta['changed']+delta['removed'])
    for row in result['results']:
        ident=row['id']
        row['use_family']=s['semantic']['candidate_families'][ident]
        row['local_feedback']=[q for q in s['reviewed_local_supplements'] if ident in q['subjects'] and not (stale&set(q['subjects']))]
        row['stale_feedback_withheld']=sum(1 for q in s['reviewed_local_supplements'] if ident in q['subjects'] and stale&set(q['subjects']))
    result['semantic_scope']=s['semantic']['scope'];result['feedback_scope']=s['scope']
    return result

def verify():
    b,r,s=load();replayed=run(b,current_nodes())
    if replayed!=r:raise ValueError('local receipt replay mismatch (including runtime or PCM); do not silently rebind')
    return {'receipt_replayed_exact':True,'actual_calls':len(r['rows']),'unique_candidates':len(USED),'reviewed_supplements':len(s['reviewed_local_supplements']),'semantic':s['semantic']['stats'],'execution_authority':False}

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    for a in ('build','stats','verify','relations','feedback'):sub.add_parser(a)
    q=sub.add_parser('query');q.add_argument('unit');q.add_argument('--candidate');q.add_argument('--facts',default='{}')
    args=p.parse_args()
    if args.action=='build':result=build(read_baseline(),json.loads(RECEIPT.read_text()))
    elif args.action=='verify':result=verify()
    else:
        b,r,s=load()
        if args.action=='stats':result=s['semantic']['stats']|{'reviewed_supplements':len(s['reviewed_local_supplements']),'scope':s['scope']}
        elif args.action=='relations':result=s['semantic']
        elif args.action=='feedback':result=s['reviewed_local_supplements']
        else:result=query(b,s,current_nodes(),args.unit,json.loads(args.facts),args.candidate)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
