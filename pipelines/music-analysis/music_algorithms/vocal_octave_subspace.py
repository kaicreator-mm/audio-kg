"""Conditional octave subspace evidence, not voice identity or pitch truth."""
import math
import numpy as np

RATE = 16000
SIZE = 2048


def compare_octave(vocal, residual, first_hz, second_hz):
    """Fit exact harmonics of lower candidate, preserving reported detuning.

    Odd incremental power measures improvement over the shared even model.
    Upper-only and lower-even-only signals are indistinguishable by design.
    """
    lo, hi = sorted((float(first_hz), float(second_hz)))
    if not (math.isfinite(lo) and math.isfinite(hi) and 65 <= lo < hi <= 1200):
        raise ValueError("invalid pitch")
    detune = 1200*math.log2(hi/lo)-1200
    if abs(detune) > 50:
        raise ValueError("not an octave pair")
    t = np.arange(SIZE)/RATE
    w = np.sqrt(np.hanning(SIZE))
    ks = np.arange(1, 13)
    ks = ks[ks*lo < RATE/2]
    phase = 2*np.pi*t[:, None]*lo*ks
    basis = np.stack((np.sin(phase), np.cos(phase)), axis=2).reshape(SIZE, -1)*w[:, None]
    # Include a DC intercept in both models; report energy after weighted demeaning.
    dc = w[:, None]
    even = np.concatenate((dc, basis[:, np.repeat(ks % 2 == 0, 2)]), axis=1)
    full = np.concatenate((dc, basis), axis=1)
    q0, r0 = np.linalg.qr(even, mode="reduced")
    q1, r1 = np.linalg.qr(full, mode="reduced")
    if np.linalg.matrix_rank(r0) != even.shape[1] or np.linalg.matrix_rank(r1) != full.shape[1]:
        raise ValueError("rank deficient harmonic basis")

    def evidence(samples):
        x = np.asarray(samples, dtype=float)
        if x.shape != (SIZE,) or not np.isfinite(x).all():
            raise ValueError("finite 2048-sample mono frame required")
        peak = np.max(np.abs(x))
        if peak == 0:
            return {"shared_even_fraction": None, "incremental_odd_fraction": None, "unexplained_fraction": None}
        y = x/peak
        y = (y-np.average(y, weights=w*w))*w
        power = float(y@y)
        if power <= np.finfo(float).eps:
            return {"shared_even_fraction": None, "incremental_odd_fraction": None, "unexplained_fraction": None}
        e0 = float(np.sum((q0.T@y)**2))
        e1 = float(np.sum((q1.T@y)**2))
        shared = float(np.clip(e0/power, 0, 1))
        total = float(np.clip(e1/power, shared, 1))
        return {"shared_even_fraction": shared, "incremental_odd_fraction": total-shared,
                "unexplained_fraction": 1-total}

    return {"lower_anchor_hz": lo, "reported_upper_hz": hi, "upper_detuning_cents": detune,
            "harmonics": len(ks), "vocal": evidence(vocal), "residual": evidence(residual),
            "identity": "NOT_ASSESSED", "selected_f0": None}
