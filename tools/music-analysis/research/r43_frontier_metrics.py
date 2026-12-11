"""Candidate-independent numerical components for F12; no execution/quality grant.

Callers must separately bind exact clocks, withheld truth, rights, frozen
comparators and expected cohorts. Never infer those facts from numeric arrays.
Undefined ratios and failed/abstained events remain explicit.
"""
import math
import numpy as np
from paired_contracts import check
from music_algorithms.separation import si_sdr

def _array(x, *, complex_ok=False):
    a = np.asarray(x)
    check(a.dtype.kind in ("fci" if complex_ok else "fi"), "numeric array")
    a = np.asarray(a, dtype=np.complex128 if complex_ok else np.float64)
    check(0 < a.size <= 5_760_000 and np.isfinite(a).all(), "finite bounded array")
    return a

def _pair(*xs, complex_ok=False):
    a = tuple(_array(x, complex_ok=complex_ok) for x in xs)
    check(all(x.shape == a[0].shape for x in a), "aligned geometry")
    return a

def _mask(mask, shape):
    a = np.asarray(mask)
    check(a.dtype == np.bool_ and a.shape == shape, "exact boolean mask")
    return a

def _power(a):
    return float(np.sum(np.abs(a) ** 2, dtype=np.float64))

def _ratio(old, new, *, db=False):
    if not math.isfinite(old) or not math.isfinite(new):
        raise ValueError("nonfinite energy")
    if old == 0:
        return {"state": "ZERO_BASELINE", "value": None}
    if new == 0 and db:
        return {"state": "PERFECT_RECONSTRUCTION", "value": None}
    return {"state": "MEASURED", "value": (
        10 * (math.log10(old) - math.log10(new)) if db
        else 100 * (1 - new / old))}

def pitch_events(expected, outcomes):
    """Exact event IDs; all failures/abstentions retained in denominators."""
    check(isinstance(expected, dict) and 0 < len(expected) <= 10000
          and set(expected) == set(outcomes), "frozen event set")
    pos = neg = amb = correct = edited = neg_failed = abstain = failed = 0
    counts = {cls: {st: 0 for st in ("PREDICTED", "ABSTAIN", "FAILED")}
              for cls in ("TARGET", "CLEAN", "AMBIGUOUS")}
    for k, ref in expected.items():
        check(type(k) is str and bool(k) and set(ref) == {"class", "target_cents"}, "reference event")
        p = outcomes[k]
        check(set(p) == {"state", "target_cents", "intervened"}, "outcome event")
        cls, target = ref["class"], ref["target_cents"]
        st, pred, intervention = p["state"], p["target_cents"], p["intervened"]
        check(cls in ("TARGET", "CLEAN", "AMBIGUOUS"), "reference class")
        check((target is None if cls == "AMBIGUOUS" else type(target) in (int, float)
               and math.isfinite(target)), "reference target")
        check(st in ("PREDICTED", "ABSTAIN", "FAILED"), "outcome state")
        check((type(pred) in (int, float) and math.isfinite(pred) and type(intervention) is bool)
              if st == "PREDICTED" else pred is None and intervention is False
              if st == "ABSTAIN" else pred is None and intervention is None, "outcome payload")
        counts[cls][st] += 1
        failed += st == "FAILED"
        if cls == "TARGET":
            pos += 1
            correct += st == "PREDICTED" and abs(pred - target) <= 50
        elif cls == "CLEAN":
            neg += 1
            edited += intervention is True
            neg_failed += st == "FAILED"
        else:
            amb += 1
            abstain += st == "ABSTAIN"
    totals = {st: sum(row[st] for row in counts.values())
              for st in ("PREDICTED", "ABSTAIN", "FAILED")}
    check(tuple(sum(counts[cls].values()) for cls in ("TARGET", "CLEAN", "AMBIGUOUS"))
          == (pos, neg, amb) and sum(totals.values()) == len(expected)
          and totals["FAILED"] == failed and counts["CLEAN"]["FAILED"] == neg_failed
          and counts["AMBIGUOUS"]["ABSTAIN"] == abstain, "outcome conservation")
    pct = lambda x, n: 100 * x / n if n else None
    return dict(expected_events=len(expected), outcome_counts=counts, outcome_totals=totals,
                positive=pos, negative=neg, ambiguous=amb, matched=correct,
                unnecessary=edited, failed_negative=neg_failed, failed=failed,
                ambiguous_abstained=abstain, selection_pct=pct(correct, pos),
                unnecessary_pct=pct(edited, neg),
                negative_worst_case_pct=pct(edited + neg_failed, neg),
                ambiguous_abstention_pct=pct(abstain, amb))

def pitch_render_error(withheld_cents, measured_cents):
    """Explicit-target render measured separately from target selection."""
    r, p = _pair(withheld_cents, measured_cents)
    check(r.ndim == 1, "event vector")
    e = np.abs(p - r)
    return dict(n=int(e.size), median_cents=float(np.median(e)),
                p95_cents=float(np.percentile(e, 95)), max_cents=float(e.max()))

def support_change(source, output, authorized):
    """Fixed sample-clock support, max absolute and energy residual outside."""
    a, b = _pair(source, output)
    check(a.ndim in (1, 2), "PCM geometry")
    m = _mask(authorized, (a.shape[0],))
    residual = (b - a)[~m]
    return dict(outside_frames=int((~m).sum()),
                max_abs=float(np.max(np.abs(residual))) if residual.size else None,
                energy=_power(residual) if residual.size else None)

def formant_error(withheld_hz, bypass_hz, mature_hz, candidate_hz):
    """Actual numeric formant error in cents; no estimator/identity inference."""
    r, b, m, c = _pair(withheld_hz, bypass_hz, mature_hz, candidate_hz)
    check(r.ndim == 2 and 1 <= r.shape[1] <= 5 and
          all(np.all(x > 0) for x in (r, b, m, c)), "positive frame/formant matrix")
    def err(x):
        return float(np.mean(np.abs(1200 * (np.log2(x) - np.log2(r)))))
    eb, em, ec = map(err, (b, m, c))
    return dict(frames=r.shape[0], formants=r.shape[1], bypass_mae_cents=eb,
                mature_mae_cents=em, candidate_mae_cents=ec,
                improvement_pct=_ratio(eb, ec),
                candidate_minus_mature_cents=ec - em)

def neutral_warp_residual(reference_db, measured_db):
    r, p = _pair(reference_db, measured_db)
    e = np.abs(p-r)
    return dict(n=int(e.size), max_abs_db=float(e.max()),
                rms_db=float(np.sqrt(np.mean(e*e))))

def spectral_repair(clean, degraded, mature, candidate, damaged):
    """Common complex spectral grid, independent scoring mask only."""
    r, b, m, c = _pair(clean, degraded, mature, candidate, complex_ok=True)
    check(r.ndim == 2, "spectral grid")
    mask = _mask(damaged, r.shape)
    check(bool(mask.any()) and bool((~mask).any()), "damage and observed bins required")
    def error(x): return _power((x-r)[mask])
    eb, em, ec = map(error, (b, m, c))
    return dict(masked_bins=int(mask.sum()), observed_bins=int((~mask).sum()),
                degraded_error_energy=eb, mature_error_energy=em, candidate_error_energy=ec,
                candidate_improvement_db=_ratio(eb, ec, db=True),
                mature_improvement_db=_ratio(eb, em, db=True),
                observed_residual_energy=_power((c-b)[~mask]),
                observed_max_abs=float(np.abs((c-b)[~mask]).max()))

def stem_restore(dry, frozen, candidate):
    """Reuse accepted SI-SDR; separate gain-sensitive target error from SI-SDR."""
    r, b, c = _pair(dry, frozen, candidate)
    check(r.ndim == 2 and r.shape[1] in (1, 2), "PCM frames/channels")
    sb, sc = si_sdr(r, b), si_sdr(r, c)
    delta = sc["db"] - sb["db"] if sc["state"] == sb["state"] == "MEASURED" else None
    ep = _power(r)
    return dict(frozen_si_sdr=sb, candidate_si_sdr=sc, improvement_db=delta,
                dry_energy=ep, frozen_error_energy=_power(b-r),
                candidate_error_energy=_power(c-r),
                relative_candidate_error=_power(c-r)/ep if ep else None,
                candidate_peak=float(np.max(np.abs(c))),
                candidate_dc=[float(v) for v in c.mean(axis=0)])
