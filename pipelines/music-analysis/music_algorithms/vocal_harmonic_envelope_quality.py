"""Diagnostics for the existing shared harmonic-envelope candidate, never truth.
Caller supplies same-role time-bound frames; no calibrated accept threshold.
"""
import numpy as np
if __package__:
    from .vocal_harmonic_envelope import describe, GRID, SIZE, RATE
else:
    from vocal_harmonic_envelope import describe, GRID, SIZE, RATE


def centered_rms(a, b):
    d = np.asarray(a) - np.asarray(b)
    return float(np.sqrt(np.mean((d - d.mean()) ** 2)))


def shared_support(a, b):
    return np.array([x['state'] == y['state'] == 'BRACKETED'
                     for x, y in zip(a['support'], b['support'])])


def assess(frames, pitches, *, perturbation=0.01):
    """Return explicit support and sensitivity; never infer stationarity from fit.

    Split halves are temporal in the caller's supplied order. Sensitivity tests
    a common relative pitch bias, not every possible error in F0.
    """
    if not np.isfinite(perturbation) or not 0 < perturbation <= .03:
        raise ValueError('pitch perturbation')
    x, p = np.asarray(frames, dtype=float), np.asarray(pitches, dtype=float)
    base = describe(x, p)
    if base is None:
        return None
    base_support = np.array([s['state'] == 'BRACKETED' for s in base['support']])
    # Cross-fit independent temporal halves, compare only their common support.
    halves = {'state': 'INSUFFICIENT_COMMON_SUPPORT', 'common_points': 0, 'centered_rmse_log': None}
    if len(x) >= 4:
        a, b = describe(x[:len(x)//2], p[:len(x)//2]), describe(x[len(x)//2:], p[len(x)//2:])
        if a is not None and b is not None:
            k = shared_support(a, b)
            halves['common_points'] = int(k.sum())
            if k.sum() >= 3:
                halves.update(state='DESCRIPTIVE_ONLY', centered_rmse_log=centered_rms(np.asarray(a['log_envelope'])[k], np.asarray(b['log_envelope'])[k]))
    # Compare refits at common +/- F0 bias; only geometry common to each fit.
    sensitivity = []
    for sign in (-1, 1):
        pp = p * (1 + sign*perturbation)
        q = {'relative_bias': sign*perturbation, 'common_points': 0, 'centered_rmse_log': None, 'state': 'UNAVAILABLE'}
        if np.all((65 <= pp) & (pp <= 1200)):
            alt = describe(x, pp)
            if alt is not None:
                k = shared_support(base, alt)
                q.update(common_points=int(k.sum()), state='INSUFFICIENT_COMMON_SUPPORT')
                if k.sum() >= 3:
                    q.update(state='DESCRIPTIVE_ONLY', centered_rmse_log=centered_rms(np.asarray(base['log_envelope'])[k], np.asarray(alt['log_envelope'])[k]))
        sensitivity.append(q)
    # Leave-one-frame-out prediction of measured harmonic amplitudes. Gain is
    # removed within each held-out frame. Never score unsupported extrapolation.
    heldout = []
    h = np.hanning(SIZE); t = np.arange(SIZE)/RATE
    for i, (frame, f0) in enumerate(zip(x, p)):
        q = {'frame_index': i, 'points': 0, 'centered_rmse_log': None, 'state': 'INSUFFICIENT_COMMON_SUPPORT'}
        if len(x) >= 3:
            mask = np.arange(len(x)) != i
            fit = describe(x[mask], p[mask])
            if fit is not None:
                y = frame / np.max(np.abs(frame)); y = (y-y.mean())*h
                f = np.arange(1, int(4000/f0)+1)*f0; f = f[f>=250]
                amp = np.abs(np.exp(-2j*np.pi*f[:,None]*t)@y)*2/h.sum()
                j = np.searchsorted(GRID, f, side='right')-1
                valid = (j>=0)&(j<len(GRID)-1)&(amp>=max(amp)*1e-4)&(amp>1e-12)
                j = np.clip(j,0,len(GRID)-2)
                s = np.array([v['state']=='BRACKETED' for v in fit['support']])
                valid &= s[j]&s[j+1]
                q['points'] = int(valid.sum())
                if valid.sum() >= 3:
                    q.update(state='DESCRIPTIVE_ONLY', centered_rmse_log=centered_rms(np.log(amp[valid]), np.interp(f[valid], GRID, fit['log_envelope'])))
        heldout.append(q)
    return {'scope':'DIAGNOSTICS_ONLY_NOT_STATIONARITY_OR_F0_TRUTH','base_supported_points':int(base_support.sum()),
            'base_fit_rms_log':base['fit_rms_log'],'temporal_halves':halves,'pitch_sensitivity':sensitivity,
            'heldout':heldout,'source_identity':'NOT_ASSESSED','production_adoption':False}
