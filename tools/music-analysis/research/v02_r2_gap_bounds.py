"""Exact finite-window bounds from R2 paired aggregate evidence, not row replay."""
from fractions import Fraction

BUCKETS = ('both_abstain', 'left_only', 'right_only', 'both_agree', 'both_conflict')


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def bounds(row):
    rate = row['rate']
    need(type(rate) is int and rate > 0, 'native rate')
    pairs = row['comparison_native_frames']
    unit = 2 * rate

    def windows(name):
        p = pairs[name]
        need(set(p) == set(BUCKETS) and all(type(v) is int and v >= 0 and v % unit == 0 for v in p.values())
             and sum(p.values()) == 10 * unit, 'fixed 20s geometry')
        return {k: v // unit for k, v in p.items()}

    c = windows('raw_cqt__hpss_cqt')
    s = windows('raw_stft__hpss_stft')
    h = windows('hpss_cqt__hpss_stft')
    need(c['left_only'] == c['both_conflict'] == s['left_only'] == s['both_conflict'] == 0,
         'raw labels must be preserved within each extractor')
    rc, rs = c['both_agree'], s['both_agree']
    hc = h['left_only'] + h['both_agree'] + h['both_conflict']
    hs = h['right_only'] + h['both_agree'] + h['both_conflict']
    need(rc+c['right_only'] == hc and rs+s['right_only'] == hs, 'pair marginals')
    coverage = row['coverage']
    need(all(abs(coverage[k]-n/10) < 1e-12 for k,n in [('raw_cqt',rc),('raw_stft',rs),('hpss_cqt',hc),('hpss_stft',hs)]), 'coverage readback')
    # DP: raw CQT count, raw STFT count, common gap, gap fill, raw conflict.
    states = {(0,0,0,0,0)}
    for k in BUCKETS:
        for _ in range(h[k]):
            next_states = set()
            for a,b,g,f,q in states:
                for x in range(1 + int(k in ('left_only','both_agree','both_conflict'))):
                    for y in range(1 + int(k in ('right_only','both_agree','both_conflict'))):
                        if a+x > rc or b+y > rs:
                            continue
                        gap = not (x or y)
                        fill = gap and k in ('left_only','right_only','both_agree')
                        conflict = x and y and k == 'both_conflict'
                        next_states.add((a+x,b+y,g+gap,f+fill,q+conflict))
            states = next_states
    outcomes = [(g,f,q,10-g-q,10-g-q+f) for a,b,g,f,q in states if (a,b)==(rc,rs)]
    need(outcomes, 'infeasible paired evidence')
    names = ('common_gap_seconds','gap_fill_seconds','raw_conflict_seconds','raw_candidate_seconds','guarded_candidate_seconds')
    return {k: [2*min(v[i] for v in outcomes), 2*max(v[i] for v in outcomes)] for i,k in enumerate(names)}


def aggregate(rows):
    need(bool(rows) and len({r['ordinal'] for r in rows}) == len(rows), 'unique sources')
    out = [{'ordinal': r['ordinal'], **bounds(r)} for r in rows]
    keys = [k for k in out[0] if k != 'ordinal']
    return {'rows': out, 'total_seconds': 20*len(rows), 'bounds': {k:[sum(r[k][i] for r in out) for i in (0,1)] for k in keys}, 'independent_accuracy':'NOT_ASSESSED','acceptedClaims':0}
