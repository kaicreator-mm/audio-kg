"""Observation-only nearest and diatonic-set baselines for F06; no truth input."""
import math

SCALE = (0, 2, 4, 5, 7, 9, 11)
SETS = tuple(sorted({tuple(sorted((r + v) % 12 for v in SCALE)) for r in range(12)}))


def compare(centers):
    """Both routes receive the same frozen centers; None is unsupported.

    Relative major/minor share a pitch-class set, not an inferred tonic/mode.
    Do not infer a key from one or two reliable pitch classes. All compatible
    sets must agree on a unique correction; no arbitrary tie resolution.
    Returns proposals only; the common renderer and its guards are external.
    """
    if type(centers) is not tuple or not 1 <= len(centers) <= 256:
        raise ValueError('explicit bounded observation tuple')
    if any(m is not None and (type(m) not in (int, float) or not math.isfinite(m)
                              or not 69+12*math.log2(80/440) <= m <= 69+12*math.log2(600/440))
           for m in centers):
        raise ValueError('finite observed MIDI in existing F06 range')
    stable = tuple(sorted({round(m)%12 for m in centers if m is not None and abs(m-round(m)) <= .1+1e-12}))
    scales = tuple(s for s in SETS if set(stable).issubset(s)) if len(stable)>=3 else ()
    def decision(state, target=None):
        return dict(state=state, target_midi=target)
    def nearest(m, candidates):
        if not candidates:
            return None
        d = min(abs(n-m) for n in candidates)
        best = [n for n in candidates if abs(abs(n-m)-d)<=1e-12]
        return best[0] if len(best)==1 else None
    rows = []
    for m in centers:
        if m is None:
            n=k=decision('ABSTAIN_UNVOICED')
        elif abs(m-round(m))<=.1+1e-12:
            n=k=decision('NO_CHANGE')
        else:
            possible=tuple(j for j in range(math.floor(m)-1,math.ceil(m)+2)
                           if 38-1e-9<=abs(j-m)*100<=62+1e-9)
            p=nearest(m,possible)
            n=decision('PROPOSE_EDIT',p) if p is not None else decision('ABSTAIN_AMBIGUOUS')
            if not scales:
                k=decision('ABSTAIN_KEY_UNSUPPORTED')
            else:
                choices=tuple(nearest(m,tuple(j for j in possible if j%12 in s)) for s in scales)
                q=choices[0]
                k=decision('PROPOSE_EDIT',q) if q is not None and all(j==q for j in choices) else decision('ABSTAIN_AMBIGUOUS')
        rows.append(dict(observed_midi=m, nearest=dict(n), key=dict(k)))
    return dict(stable_pitch_classes=stable, compatible_pitch_class_sets=scales,
                rows=rows, quality='NOT_ASSESSED', execution_authority=False)
