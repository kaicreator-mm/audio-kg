"""Join development candidate replay with independently supplied chord reference.

No source audio, reference creation, runtime dispatch, or qualification authority.
Plan across the entire observed group before joining any reference subset.
"""
from v02_candidate_fusion import fuse, need, validate
from v02_cost_policy import RAW, ALL, plan, compare
from v02_reference_score import paired

BASE = ALL + ('adaptive_cqt',)
ROUTES = BASE + ('raw_fusion', 'full_fusion', 'gap_half', 'gap_all')


def build(items,*,cohort='B3'):
    need(bool(items) and cohort in ('B3','B4_ENGINEERING','E01_ENGINEERING','E02_ENGINEERING','E03_ENGINEERING','E04_ENGINEERING','E05_ENGINEERING','E06_ENGINEERING','E07_ENGINEERING'), 'nonempty observed cohort')
    first,last={'B3':(41,60),'B4_ENGINEERING':(61,80),'E01_ENGINEERING':(1,20),'E02_ENGINEERING':(1,20),'E03_ENGINEERING':(1,20),'E04_ENGINEERING':(1,20),'E05_ENGINEERING':(1,20),'E06_ENGINEERING':(1,20),'E07_ENGINEERING':(1,20)}[cohort]
    keys = set(); groups = {0: [], 1: []}
    for x in items:
        key = tuple(x['key']); lo, hi, rate = (x[k] for k in ('lo','hi','rate'))
        need(len(key)==2 and all(type(v) is int for v in key) and first<=key[0]<=last
             and key[1] in (0,1,2) and key not in keys, 'development interval identity')
        need(type(rate) is int and rate>0 and type(lo) is int and type(hi) is int
             and 0<=lo<hi and hi-lo==20*rate, 'native clock')
        need(isinstance(x['source'],str) and x['source'], 'source identity')
        need(set(x['routes'])==set(BASE), 'all five observed routes required')
        for rows in x['routes'].values(): validate(rows,lo,hi)
        keys.add(key); groups[int(key[1]!=0)].append(x)
    result = {}; budgets = {}
    for kind, xs in groups.items():
        if not xs: continue
        ranked=[]; raw={}
        for x in xs:
            key=tuple(x['key']); z=fuse({k:x['routes'][k] for k in RAW},x['lo'],x['hi'])
            raw[key]=z
            ranked.append(dict(key=key,total_frames=z['total_frames'],abstain_frames=z['state_frames'].get('ABSTAIN',0)))
        half=plan(ranked,len(xs)//2); all_gaps=plan(ranked,len(xs))
        hs=set(half['selected']); ag=set(all_gaps['selected'])
        budgets['representative' if kind else 'first']=dict(intervals=len(xs),half=half,all_gaps=all_gaps)
        for x in xs:
            key=tuple(x['key']); lo,hi=x['lo'],x['hi']; routes={k:x['routes'][k] for k in ALL}
            predictions={**x['routes'],'raw_fusion':raw[key]['rows'],'full_fusion':fuse(routes,lo,hi)['rows'],
                         'gap_half':compare(routes,lo,hi,selected=key in hs)['rows'],
                         'gap_all':compare(routes,lo,hi,selected=key in ag)['rows']}
            result[key]=dict(source=x['source'],rate=x['rate'],lo=lo,hi=hi,predictions=predictions)
    return result,budgets


def evaluate(items, references):
    predictions,budgets=build(items)
    need(bool(references),'reference subset required')
    seen=set(); rows=[]
    for ref in references:
        key=tuple(ref['key']); need(key in predictions and key not in seen,'reference identity')
        pred=predictions[key]
        need(all(ref[k]==pred[k] for k in ('source','rate','lo','hi')),'reference source/clock mismatch')
        seen.add(key)
        rows.append((key,dict(**pred,group=ref['group'],reference=ref['reference'])))
    # Reference authority and sufficiency remain the caller's existing contract.
    return dict(format='audio-kg-r82-r3-policy-reference-arithmetic/1',
                observed_intervals=len(predictions),reference_intervals=len(rows),budgets=budgets,
                first=paired([r for k,r in rows if k[1]==0]) if any(k[1]==0 for k,r in rows) else None,
                representative=paired([r for k,r in rows if k[1]!=0]) if any(k[1]!=0 for k,r in rows) else None,
                combined=paired([r for _,r in rows]),reference_authority='NOT_VERIFIED_BY_ARITHMETIC',acceptedClaims=0)


def load_wave(path, head, start, batch_pin, candidate_pin):
    from v02_batch3_feedback import load_wave as verify_wave, read
    verified=verify_wave(path,head,start,batch_pin,candidate_pin)
    candidate=read(path/'candidate-tools/result.private.json',candidate_pin)
    need(len(verified)==len(candidate['rows']),'verified row count')
    items=[]
    for v,item in zip(verified,candidate['rows']):
        r=item['result']; key=[r['ordinal'],r['section']]
        need(key==[v['ordinal'],v['section']] and r['source_sha256']==v['source_sha256'],'verified identity')
        items.append(dict(key=key,source=r['source_sha256'],rate=v['rate'],lo=r['interval'][0],hi=r['interval'][1],routes={k:r['candidate_rows'][k] for k in BASE}))
    return items
