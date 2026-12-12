"""Fixed-denominator F07 positive-pair aggregation; annotation bounds only."""
import math

STRATA = (-200, -100, -50, 50, 100, 200)
ARMS = ('BYPASS', 'EXACT_X41', 'FULL_BIN', 'HARMONIC')
STATES = ('MEASURED', 'ABSTAIN_SILENCE', 'ABSTAIN_POLES', 'FAILED_FIT', 'NOT_RUN')


def bounds(x):
    if (type(x) is not tuple or len(x) != 2 or
            any(type(v) not in (int, float) or not math.isfinite(v) or abs(v)>5000 for v in x)
            or x[0]>x[1]):
        raise ValueError('ordered finite Hz bounds')
    return x


def mean(rows):
    return tuple(math.fsum(r[i] for r in rows)/len(rows) for i in (0,1))


def pair(summary):
    n = summary['expected_frames']
    unknown = summary['unknown_reference_frames']
    counts = summary['counts']
    if (type(n) is not int or not 1<=n<=750 or type(unknown) is not int
            or not 0<=unknown<=n or type(counts) is not dict or set(counts)!=set(ARMS)):
        raise ValueError('fixed pair frame denominator')
    for a in ARMS:
        c = counts[a]
        if (type(c) is not dict or set(c)!=set(STATES) or
                any(type(v) is not int or v<0 for v in c.values()) or sum(c.values())!=n):
            raise ValueError('complete frame accounting')
    complete = unknown==0 and all(counts[a]['MEASURED']==n for a in ARMS)
    if summary['complete'] is not complete or summary['quality']!='NOT_ASSESSED' or summary['execution_authority'] is not False:
        raise ValueError('pair completeness or scope mismatch')
    diff = summary['harmonic_minus_arm_hz']
    margin = summary['reduction_10pct_margin_hz']
    if not complete:
        if diff is not None or margin is not None:
            raise ValueError('incomplete pair cannot claim complete bounds')
        return dict(state='INCOMPLETE', frames=n, unknown=unknown, counts=counts,
                    harmonic_minus_x41_hz=None, reduction_margin_hz=None)
    if type(diff) is not dict or set(diff)!=set(ARMS[:-1]):
        raise ValueError('exact comparators')
    for v in diff.values():
        if type(v) is not tuple or len(v)!=4:
            raise ValueError('four formants')
        for b in v: bounds(b)
    return dict(state='COMPLETE', frames=n, unknown=unknown, counts=counts,
                harmonic_minus_x41_hz=mean(diff['EXACT_X41']),
                reduction_margin_hz=None if margin is None else bounds(margin))


def aggregate(clips, records):
    """Exactly six declared positive clip IDs; each signed stratum has six slots.

    Records are (clip_id, cents, status, pair_summary_or_None). No control or
    truth provenance is established here. Bounds are equal-clip averages,
    not statistical confidence, cross-stratum pooling, or a quality decision.
    """
    if (type(clips) is not tuple or len(clips)!=6 or
            any(type(c) is not str or not c.strip() for c in clips) or len(set(clips))!=6):
        raise ValueError('six distinct declared positive clip IDs')
    if type(records) is not tuple or len(records)>36:
        raise ValueError('bounded explicit pair records')
    rows = {}
    for r in records:
        if type(r) is not tuple or len(r)!=4:
            raise ValueError('pair record')
        c,s,state,summary = r
        if type(c) is not str or c not in clips or type(s) is not int or s not in STRATA or (c,s) in rows:
            raise ValueError('duplicate or out-of-design pair')
        if state=='SCORED' and type(summary) is dict:
            try: rows[c,s]=pair(summary)
            except (KeyError,TypeError) as exc: raise ValueError('malformed pair summary') from exc
        elif state in ('FAIL','NOT_RUN') and summary is None:
            rows[c,s]=dict(state=state)
        else:
            raise ValueError('explicit scored/fail/not-run outcome')
    groups={}
    for s in STRATA:
        slots={c:rows.get((c,s),dict(state='NOT_RUN')) for c in clips}
        counts={k:sum(v['state']==k for v in slots.values()) for k in ('COMPLETE','INCOMPLETE','FAIL','NOT_RUN')}
        done=counts['COMPLETE']==6
        vals=list(slots.values())
        groups[s]=dict(expected_pairs=6,counts=counts,slots=slots,
            harmonic_minus_x41_hz=mean([v['harmonic_minus_x41_hz'] for v in vals]) if done else None,
            reduction_margin_hz=mean([v['reduction_margin_hz'] for v in vals]) if done and all(v['reduction_margin_hz'] is not None for v in vals) else None)
    return dict(expected_pairs=36,strata=groups,annotation_uncertainty_only=True,
                statistical_confidence='NOT_ASSESSED',quality='NOT_ASSESSED',execution_authority=False)
