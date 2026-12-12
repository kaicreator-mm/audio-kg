"""F07 evaluator-side fixed-denominator paired uncertainty arithmetic; no audio access."""
import math
from collections import Counter

ARMS = ('BYPASS', 'EXACT_X41', 'FULL_BIN', 'HARMONIC')
STATES = ('MEASURED', 'ABSTAIN_SILENCE', 'ABSTAIN_POLES', 'FAILED_FIT', 'NOT_RUN')


def _number(x):
    return type(x) in (int, float) and math.isfinite(x) and 150 <= x <= 5000


def _error_bounds(p, lo, hi):
    return max(lo-p, p-hi, 0.), max(abs(p-lo), abs(p-hi))


def _difference_bounds(p, q, lo, hi, weight=1.):
    # Extrema of |p-t| - weight*|q-t| on the SAME truth interval:
    # a piecewise-linear function with breakpoints at p and q.
    pts = (lo, hi, min(hi, max(lo, p)), min(hi, max(lo, q)))
    vals = [abs(p-t)-weight*abs(q-t) for t in pts]
    return min(vals), max(vals)


def _mean_bounds(rows):
    return tuple(math.fsum(r[i] for r in rows)/len(rows) for i in (0, 1))


def score(frames, ticks, truth, arms):
    """One clip; exact native-clock ticks, F1-F4 truth intervals or None.

    Truth intervals are external evaluator assertions, not authentication.
    Each arm supplies the same tick keys with state/hz fields, including failed
    or unmeasured frames. All Hz tuples are ordered F1-F4. No candidate access.
    Bounds express annotation uncertainty only, not statistical confidence.
    No adoption or quality decision; material loss and protection external.
    """
    if (type(frames) is not int or not 1920 <= frames <= 720000 or
            type(ticks) is not tuple or not 1 <= len(ticks) <= 750 or
            any(type(t) is not int or t % 3 or not 960 <= t <= frames-960 for t in ticks) or
            any(b-a < 960 for a, b in zip(ticks, ticks[1:]))):
        raise ValueError('frozen native clock')
    if type(truth) is not dict or set(truth) != set(ticks) or type(arms) is not dict or set(arms) != set(ARMS):
        raise ValueError('exact truth ticks and arms')
    for arm in ARMS:
        if type(arms[arm]) is not dict or set(arms[arm]) != set(ticks):
            raise ValueError('exact arm ticks')
    counts = {a: Counter({s: 0 for s in STATES}) for a in ARMS}
    errors = {a: [[] for _ in range(4)] for a in ARMS}
    differences = {a: [[] for _ in range(4)] for a in ARMS[:-1]}
    margins = [[] for _ in range(4)]
    unknown = 0
    for t in ticks:
        r = truth[t]
        if r is None:
            unknown += 1
        elif (type(r) is not tuple or len(r) != 4 or
              any(type(v) is not tuple or len(v) != 2 or not all(map(_number,v)) or v[0] > v[1] for v in r) or
              any(a[1] >= b[0] for a,b in zip(r,r[1:]))):
            raise ValueError('ordered distinct F1-F4 reference intervals')
        values = {}
        for a in ARMS:
            row = arms[a][t]
            if type(row) is not dict or set(row) != {'state','hz'} or row['state'] not in STATES:
                raise ValueError('explicit outcome')
            st, hz = row['state'], row['hz']
            if st == 'MEASURED':
                if (type(hz) is not tuple or len(hz) != 4 or not all(map(_number,hz)) or
                        any(v >= w for v,w in zip(hz,hz[1:]))):
                    raise ValueError('ordered observed F1-F4')
                values[a] = hz
                if r is not None:
                    for i,(p,(lo,hi)) in enumerate(zip(hz,r)):
                        errors[a][i].append(_error_bounds(p,lo,hi))
            elif hz is not None:
                raise ValueError('unmeasured outcome cannot carry Hz')
            counts[a][st] += 1
        if r is not None and len(values) == len(ARMS):
            for i,(lo,hi) in enumerate(r):
                p = values['HARMONIC'][i]
                for a in ARMS[:-1]:
                    differences[a][i].append(_difference_bounds(p,values[a][i],lo,hi))
                margins[i].append(_difference_bounds(p,values['BYPASS'][i],lo,hi,.9))
    complete = not unknown and all(counts[a]['MEASURED']==len(ticks) for a in ARMS)
    summary = dict(expected_frames=len(ticks), unknown_reference_frames=unknown,
                   counts={a:dict(counts[a]) for a in ARMS}, complete=complete,
                   arm_error_hz=None, harmonic_minus_arm_hz=None, reduction_10pct_margin_hz=None,
                   reduction_lower_pct=None, reduction_upper_pct=None,
                   quality='NOT_ASSESSED', execution_authority=False)
    if not complete:
        return summary
    summary['arm_error_hz'] = {a: tuple(_mean_bounds(v) for v in errors[a]) for a in ARMS}
    summary['harmonic_minus_arm_hz'] = {a: tuple(_mean_bounds(v) for v in differences[a]) for a in ARMS[:-1]}
    # Negative margin means at least 10% reduction for every admissible truth.
    summary['reduction_10pct_margin_hz'] = _mean_bounds([v for col in margins for v in col])
    bypass_lo,bypass_hi = _mean_bounds([v for col in errors['BYPASS'] for v in col])
    candidate_lo,candidate_hi = _mean_bounds([v for col in errors['HARMONIC'] for v in col])
    if bypass_lo > 0:
        # Conservative ratio bounds (not tight), valid for common truth.
        summary['reduction_lower_pct'] = 100*(1-candidate_hi/bypass_lo)
        summary['reduction_upper_pct'] = 100*(1-candidate_lo/bypass_hi)
    else:
        summary['reduction_10pct_margin_hz'] = None
    return summary
