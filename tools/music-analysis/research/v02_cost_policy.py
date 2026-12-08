"""Cost-aware diagnostic HPSS scheduling; no audio or production execution."""
from fractions import Fraction
from collections import Counter
from v02_candidate_fusion import fuse, need

RAW=('raw_cqt','raw_stft')
ALL=RAW+('hpss_cqt','hpss_stft')


def plan(items, max_calls):
    """Offline batch budget, prioritize exact raw common-abstention fraction.
    Budget is a count of whole-interval HPSS invocations, not a time guarantee.
    """
    need(type(max_calls) is int and max_calls >= 0, 'call budget')
    seen=set(); ranked=[]
    for item in items:
        key=tuple(item['key']); n=item['total_frames']; gap=item['abstain_frames']
        need(len(key)==2 and all(type(v) is int for v in key) and key not in seen, 'interval identity')
        need(type(n) is int and type(gap) is int and 0 <= gap <= n and n>0, 'gap geometry')
        seen.add(key)
        if gap: ranked.append((Fraction(gap,n),key))
    ranked.sort(key=lambda x:(-x[0],x[1]))
    selected=[key for _,key in ranked[:max_calls]]
    return dict(selected=selected, eligible=len(ranked), calls=len(selected), budget=max_calls)


def compare(routes,lo,hi,*,selected):
    """Compare raw and all variants with gap-only fill on the same native clock.
    Existing raw conflict/candidate never overridden by supplemental labels.
    Contradictory HPSS observations are recorded, not suppressed in diagnostics.
    """
    need(type(selected) is bool and set(routes)==set(ALL),'paired replay scope')
    raw=fuse({k:routes[k] for k in RAW},lo,hi)
    full=fuse(routes,lo,hi)
    bounds=sorted({lo,hi}|{r['end_frame'] for z in (raw,full) for r in z['rows']})
    i=j=0; rows=[]; transitions=Counter(); counts=Counter(); contradictions=0
    for a,b in zip(bounds,bounds[1:]):
        while raw['rows'][i]['end_frame']<=a:i+=1
        while full['rows'][j]['end_frame']<=a:j+=1
        x,y=raw['rows'][i],full['rows'][j]; n=b-a
        z=y if selected and x['state']=='ABSTAIN' else x
        transitions[(x['state'],z['state'])]+=n
        counts[z['state']]+=n
        if selected and x['label'] is not None and y['state']=='CONFLICT':contradictions+=n
        rows.append(dict(start_frame=a,end_frame=b,state=z['state'],label=z['label'],raw_state=x['state'],full_state=y['state']))
    need(sum(counts.values())==hi-lo,'comparison denominator')
    candidate=counts['CROSS_FAMILY_AGREEMENT']+counts['SINGLE_FAMILY_CANDIDATE']
    need(candidate>=raw['candidate_frames'],'gap-only candidate preservation')
    return dict(raw_frames=raw['state_frames'],full_frames=full['state_frames'],guarded_frames=dict(counts),
                raw_candidate_frames=raw['candidate_frames'],full_candidate_frames=full['candidate_frames'],
                guarded_candidate_frames=candidate,added_candidate_frames=candidate-raw['candidate_frames'],
                supplemental_contradiction_frames=contradictions,selected=selected,total_frames=hi-lo,
                transitions=[dict(raw=x,guarded=y,frames=v) for (x,y),v in sorted(transitions.items())],rows=rows,
                independent_accuracy='NOT_ASSESSED',acceptedClaims=0)


def raw_gap_bounds(cqt,stft):
    """Bounds from marginal labeled fractions; never infer exact joint gaps."""
    need(all(type(v) in (int,float) and 0<=v<=1 for v in (cqt,stft)), 'coverage')
    return max(0.,1-cqt-stft),1-max(cqt,stft)
