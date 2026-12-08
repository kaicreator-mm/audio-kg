"""Native-clock beat reference arithmetic, not a reference authority or tempo estimator."""
from fractions import Fraction


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def events(values, lo, hi):
    need(isinstance(values, (list, tuple)) and all(type(v) is int and lo <= v < hi for v in values)
         and all(a < b for a,b in zip(values, values[1:])), 'ordered unique native events')
    return values


def match(ref, pred, rate):
    """Maximum-cardinality ordered 1:1 matching with inclusive 70ms tolerance."""
    i = j = matched = 0
    while i < len(ref) and j < len(pred):
        delta = 100 * (pred[j] - ref[i])
        if delta < -7 * rate:
            j += 1
        elif delta > 7 * rate:
            i += 1
        else:
            matched += 1
            i += 1
            j += 1
    return matched


def score(reference, prediction, lo, hi, rate, *, excluded=()):
    need(type(rate) is int and rate > 0 and type(lo) is int and type(hi) is int and 0 <= lo < hi, 'native clock')
    ref = events(reference, lo, hi); pred = events(prediction, lo, hi)
    segments = []; at = lo
    for a,b in excluded:
        need(type(a) is int and type(b) is int and at <= a < b <= hi, 'ordered disjoint exclusions')
        if at < a: segments.append((at,a))
        at = b
    if at < hi: segments.append((at,hi))
    nr = np = m = 0
    for a,b in segments:
        r = [v for v in ref if a <= v < b]; p = [v for v in pred if a <= v < b]
        nr += len(r); np += len(p); m += match(r,p,rate)
    return dict(matched_events=m, missed_events=nr-m, extra_events=np-m,
                excluded_reference_events=len(ref)-nr, excluded_prediction_events=len(pred)-np,
                evaluated_frames=sum(b-a for a,b in segments))


def metrics(counts):
    m, missed, extra = (counts[k] for k in ('matched_events','missed_events','extra_events'))
    nr, np = m+missed, m+extra
    ratio = Fraction(np,nr) if nr else None
    return dict(**counts, reference_events=nr, predicted_events=np,
                precision=m/np if np else None, recall=m/nr if nr else None,
                f1=2*m/(nr+np) if nr+np else None,
                half_double_diagnostic=dict(prediction_reference_count_ratio=float(ratio) if ratio is not None else None,
                    exact_half_count=ratio==Fraction(1,2), exact_double_count=ratio==2,
                    interpretation='COUNT_RATIO_ONLY_NOT_TEMPO_TRUTH'))


def paired(items):
    need(bool(items), 'nonempty paired set')
    routes=set(items[0]['predictions']); need(len(routes)>=2, 'paired routes')
    keys=('matched_events','missed_events','extra_events','excluded_reference_events','excluded_prediction_events')
    sums={name:dict.fromkeys(keys,0) for name in routes}
    seen={}; clocks={}; groups=set(); seconds=Fraction(0)
    for row in items:
        h,g,rate,lo,hi=(row[k] for k in ('source','group','rate','lo','hi'))
        need(isinstance(h,str) and h and isinstance(g,str) and g and set(row['predictions'])==routes,'matched scope')
        need(h not in clocks or clocks[h]==(g,rate),'source clock/group drift')
        clocks[h]=(g,rate); groups.add(g)
        need(all(hi<=a or lo>=b for a,b in seen.get(h,[])),'overlapping scope')
        seen.setdefault(h,[]).append((lo,hi))
        durations=set()
        for name,pred in row['predictions'].items():
            z=score(row['reference'],pred,lo,hi,rate,excluded=row.get('excluded',()))
            durations.add(z['evaluated_frames'])
            for k in keys:sums[name][k]+=z[k]
        need(len(durations)==1,'common evaluated scope'); seconds+=Fraction(durations.pop(),rate)
    out={k:metrics(v) for k,v in sorted(sums.items())}
    need(len({(v['reference_events'],v['excluded_reference_events']) for v in out.values()})==1,'common denominator')
    return dict(format='audio-kg-r82-beat-reference-arithmetic/1',routes=out,groups=len(groups),sources=len(seen),intervals=len(items),evaluated_seconds=float(seconds),reference_authority='NOT_VERIFIED_BY_ARITHMETIC',acceptedClaims=0)
