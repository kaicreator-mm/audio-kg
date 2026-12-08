"""R3 diagnostic candidate fusion; never promotes a label to musical truth."""
from collections import Counter

FAMILIES = {'cqt': ('raw_cqt', 'hpss_cqt'),
            'stft': ('raw_stft', 'hpss_stft')}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def validate(rows, lo, hi):
    at = lo
    need(bool(rows), 'empty candidate route')
    for r in rows:
        a, b, v = r['start_frame'], r['end_frame'], r['label']
        need(type(a) is int and type(b) is int and a == at and a < b <= hi,
             'native interval geometry')
        need(v is None or (isinstance(v, (list, tuple)) and len(v) == 2
             and type(v[0]) is int and 0 <= v[0] < 12 and v[1] in ('maj', 'min')),
             'candidate label')
        at = b
    need(at == hi, 'incomplete route')


def fuse(routes, lo, hi):
    """Union of native boundaries, family-aware agreement, explicit conflicts.

    Raw CQT/STFT are mandatory. HPSS variants are optional observations,
    not additional independent votes. Adaptive timing is deliberately separate.
    """
    need(type(lo) is int and type(hi) is int and 0 <= lo < hi, 'interval')
    allowed = {v for vs in FAMILIES.values() for v in vs}
    need({'raw_cqt', 'raw_stft'} <= set(routes) <= allowed, 'route scope')
    for rows in routes.values():
        validate(rows, lo, hi)
    boundaries = sorted({lo, hi} | {r['end_frame'] for rows in routes.values() for r in rows})
    ix = dict.fromkeys(routes, 0)
    out = []
    for a, b in zip(boundaries, boundaries[1:]):
        observed = {}
        for name, rows in routes.items():
            while rows[ix[name]]['end_frame'] <= a:
                ix[name] += 1
            v = rows[ix[name]]['label']
            observed[name] = None if v is None else tuple(v)
        families = {f: {observed[v] for v in vs if v in observed and observed[v] is not None}
                    for f, vs in FAMILIES.items()}
        labels = set().union(*families.values())
        if not labels:
            state, label = 'ABSTAIN', None
        elif len(labels) > 1:
            state, label = 'CONFLICT', None
        else:
            label = list(next(iter(labels)))
            state = 'CROSS_FAMILY_AGREEMENT' if all(families.values()) else 'SINGLE_FAMILY_CANDIDATE'
        out.append(dict(start_frame=a, end_frame=b, state=state, label=label,
                        observed={k: list(v) if v is not None else None for k, v in observed.items()},
                        intra_family_conflict=any(len(v) > 1 for v in families.values())))
    counts = Counter()
    for r in out:
        counts[r['state']] += r['end_frame'] - r['start_frame']
    need(sum(counts.values()) == hi-lo, 'fusion denominator')
    return dict(rows=out, state_frames=dict(counts), total_frames=hi-lo,
                candidate_frames=counts['CROSS_FAMILY_AGREEMENT']+counts['SINGLE_FAMILY_CANDIDATE'],
                independent_accuracy='NOT_ASSESSED', acceptedClaims=0)


def project_two_route_buckets(buckets):
    """Exact aggregate projection for raw CQT/STFT only; no invented labels."""
    keys = {'both_abstain', 'left_only', 'right_only', 'both_agree', 'both_conflict'}
    need(set(buckets) == keys and all(type(v) in (int, float) and 0 <= v < float('inf')
                                   for v in buckets.values()), 'pair buckets')
    total = sum(buckets.values())
    need(total > 0, 'nonzero denominator')
    states = dict(ABSTAIN=buckets['both_abstain'], CONFLICT=buckets['both_conflict'],
                  CROSS_FAMILY_AGREEMENT=buckets['both_agree'],
                  SINGLE_FAMILY_CANDIDATE=buckets['left_only']+buckets['right_only'])
    return dict(total=total, state_duration=states,
                candidate_fraction=(states['CROSS_FAMILY_AGREEMENT']+states['SINGLE_FAMILY_CANDIDATE'])/total,
                agreement_only_fraction=states['CROSS_FAMILY_AGREEMENT']/total,
                independent_accuracy='NOT_ASSESSED', acceptedClaims=0)
