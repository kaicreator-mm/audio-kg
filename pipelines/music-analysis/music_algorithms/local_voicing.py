"""Optional local voicing verification for existing pYIN candidates.

64ms centered evidence; no new pitch search. Fixed development thresholds
are limited to candidate evaluation, not calibrated production policy.
"""
import numpy as np

POLICY = "LOCAL_RMS_CORR_V1"


def interval_floor(mono):
    x = np.asarray(mono)
    if x.ndim != 1 or not 0 < len(x) <= 480000 or not np.isfinite(x).all():
        raise ValueError("bounded mono interval")
    return .1 * float(np.sqrt(np.mean(x.astype("float64")**2)))


def verify(mono, hz, voiced, floor):
    """Return subset mask and per-frame local evidence. Never add F0."""
    x, f, v = np.asarray(mono), np.asarray(hz), np.asarray(voiced)
    if (x.shape != (16000,) or not np.isfinite(x).all()
            or f.shape != (28,) or v.shape != (28,) or v.dtype != np.bool_
            or not np.isfinite(f[v]).all() or np.any((f[v]<65)|(f[v]>1200))
            or not np.isfinite(floor) or floor < 0):
        raise ValueError("local voicing geometry")
    out=v.copy(); evidence=[]
    for i, ok in enumerate(v):
        center=i*512+1024
        if not ok:
            evidence.append(None); continue
        a=x[center-512:center+512].astype("float64")
        rms=float(np.sqrt(np.mean(a*a)));a-=a.mean()
        lag=int(round(16000/f[i]));b,c=a[:-lag],a[lag:]
        denom=np.linalg.norm(b)*np.linalg.norm(c)
        corr=float(np.dot(b,c)/denom) if denom>1e-12 else 0.
        out[i]=rms>=floor and corr>=.6
        evidence.append(dict(interval=[center-512,center+512],rms=rms,
                             correlation=corr,accepted=bool(out[i])))
    return out,evidence
