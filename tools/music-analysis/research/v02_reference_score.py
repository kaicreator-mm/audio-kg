"""Native-clock chord reference scoring. No reference acquisition or authority claims."""
from fractions import Fraction

BUCKETS = ('correct', 'wrong', 'abstained', 'excluded')


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def label(value, reference):
    if value == 'N':
        return 'N'
    if reference and value == 'UNASSESSABLE':
        return value
    if not reference and value is None:
        return None
    need(isinstance(value, (tuple, list)) and len(value) == 2
         and type(value[0]) is int and 0 <= value[0] < 12
         and value[1] in ('maj', 'min'), 'normalized common vocabulary')
    return tuple(value)


def validate(rows, lo, hi, reference=False):
    at = lo
    out = []
    for row in rows:
        a, b = row['start_frame'], row['end_frame']
        need(type(a) is int and type(b) is int and a == at and a < b <= hi,
             'exact native interval tiling')
        out.append((a, b, label(row['label'], reference)))
        at = b
    need(at == hi, 'incomplete native interval')
    return out


def score(reference, prediction, lo, hi):
    """Count duration; N is a label, None is abstention, exclusion is reference-only."""
    need(type(lo) is int and type(hi) is int and 0 <= lo < hi, 'interval')
    ref = validate(reference, lo, hi, True)
    pred = validate(prediction, lo, hi)
    result = dict.fromkeys(BUCKETS, 0)
    i = j = 0
    while i < len(ref) and j < len(pred):
        a, b, x = ref[i]; c, d, y = pred[j]
        n = min(b, d) - max(a, c)
        need(n > 0, 'overlap')
        k = ('excluded' if x == 'UNASSESSABLE' else 'abstained' if y is None
             else 'correct' if x == y else 'wrong')
        result[k] += n
        if b <= d: i += 1
        if d <= b: j += 1
    need(i == len(ref) and j == len(pred) and sum(result.values()) == hi-lo, 'denominator')
    return result


def metrics(seconds):
    correct, wrong, abstained, excluded = (seconds[k] for k in BUCKETS)
    labeled = correct + wrong
    assessed = labeled + abstained
    return dict(**{k+'_seconds': float(seconds[k]) for k in BUCKETS},
                evaluated_seconds=float(assessed),
                coverage=float(labeled/assessed) if assessed else None,
                accuracy_on_labeled=float(correct/labeled) if labeled else None,
                accuracy_on_all_reference=float(correct/assessed) if assessed else None)


def paired(items):
    """Same reference per route and source-native interval; aggregate in seconds."""
    need(bool(items), 'nonempty paired set')
    routes = set(items[0]['predictions'])
    need(len(routes) >= 2 and all(isinstance(v,str) and v for v in routes), 'paired routes')
    sums = {v: dict.fromkeys(BUCKETS, Fraction(0)) for v in routes}
    seen = {}; groups = set(); sources = {}
    for r in items:
        h, g, rate, lo, hi = (r[k] for k in ('source', 'group', 'rate', 'lo', 'hi'))
        need(isinstance(h,str) and h and isinstance(g,str) and g and type(rate) is int
             and rate > 0 and set(r['predictions']) == routes, 'matched scope')
        need(h not in sources or sources[h] == (g,rate), 'source clock/group drift')
        sources[h] = (g,rate)
        need(all(hi <= a or lo >= b for a,b in seen.get(h,[])), 'overlapping reference scope')
        seen.setdefault(h,[]).append((lo,hi)); groups.add(g)
        for name, prediction in r['predictions'].items():
            s = score(r['reference'], prediction, lo, hi)
            for k in BUCKETS:
                sums[name][k] += Fraction(s[k], rate)
    totals = {v: metrics(s) for v,s in sorted(sums.items())}
    need(len({(x['evaluated_seconds'],x['excluded_seconds']) for x in totals.values()}) == 1,
         'common denominator')
    return dict(format='audio-kg-r82-chord-reference-arithmetic/1',
                intervals=len(items), groups=len(groups), sources=len(sources), routes=totals,
                reference_authority='NOT_VERIFIED_BY_ARITHMETIC', acceptedClaims=0)
