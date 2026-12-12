"""F10 evaluator-only sample peak/DC diagnostics on a frozen aligned pair."""
import hashlib
import re
import numpy as np

RATE = 48000


def digest(x):
    return hashlib.sha256(x.tobytes(order='C')).hexdigest()


def _pcm(x):
    if (type(x) is not np.ndarray or x.dtype != np.dtype('<f4') or x.ndim != 1
            or not 1024 <= x.size <= 30*RATE or not np.isfinite(x).all()
            or np.any(np.abs(x) > 1)):
        raise ValueError('bounded normalized mono48k float32 PCM required')
    return x


def measure(dry, frozen, candidate, support, *, sample_rate, expected_frozen_sha256):
    """Reference stays evaluator-side. No separator call or quality thresholds.

    Sample peak and full-scale sample counts are not true peak or clipping history.
    A declared clock/hash is a consistency check, not proof of source provenance.
    """
    if type(sample_rate) is not int or sample_rate != RATE:
        raise ValueError('exact 48k clock required')
    d, f, c = map(_pcm, (dry, frozen, candidate))
    n = d.size
    if f.size != n or c.size != n:
        raise ValueError('aligned lengths required')
    if (type(support) is not tuple or len(support) != 2
            or any(type(k) is not int for k in support)
            or not 0 <= support[0] < support[1] <= n
            or support[1]-support[0] < 1024):
        raise ValueError('fixed evaluation support required')
    if (type(expected_frozen_sha256) is not str
            or re.fullmatch(r'[0-9a-f]{64}', expected_frozen_sha256) is None
            or digest(f) != expected_frozen_sha256):
        raise ValueError('frozen comparator digest mismatch')
    a, b = support
    ref = d[a:b].astype(np.float64)
    dc = float(np.mean(ref))
    peak = float(np.max(np.abs(ref)))

    def row(x):
        y = x[a:b].astype(np.float64)
        yd = float(np.mean(y))
        yp = float(np.max(np.abs(y)))
        return dict(dc_signed=yd, dc_error_abs=abs(yd-dc), sample_peak=yp,
                    sample_peak_error_abs=abs(yp-peak),
                    full_scale_samples=int(np.count_nonzero(np.abs(y)==1)),
                    direct_residual_rms=float(np.sqrt(np.mean((y-ref)**2))))

    baseline, restored = row(f), row(c)
    return dict(rate=RATE, frames=int(n), support=support,
                sha256={'dry':digest(d),'frozen':digest(f),'candidate':digest(c)},
                reference=row(d), baseline=baseline, candidate=restored,
                candidate_minus_baseline={k:restored[k]-baseline[k] for k in baseline},
                outside_frames=int(n-(b-a)),
                outside_byte_exact=(f[:a].tobytes()==c[:a].tobytes()
                                    and f[b:].tobytes()==c[b:].tobytes()),
                true_peak='NOT_MEASURED', clipping_history='NOT_ASSESSED',
                quality='NOT_ASSESSED', execution_authority=False)
