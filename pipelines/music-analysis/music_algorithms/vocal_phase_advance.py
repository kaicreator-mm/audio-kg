"""Classical STFT phase-advance evidence; not the SSL phase comparator paper."""
import numpy as np

RATE=16000
SIZE=2048
HOP=256

def refine(samples, candidate_hz):
    """Refine a local frequency hypothesis, never infer voice or select F0.
    Two Hann frames; phase residual ambiguous outside +/- RATE/(2*HOP).
    """
    x=np.asarray(samples,dtype=float)
    if x.shape!=(SIZE+HOP,) or not np.isfinite(x).all() or not np.isfinite(candidate_hz) or not 65<=candidate_hz<=1200:
        raise ValueError("invalid support or frequency")
    peak=np.max(np.abs(x))
    if peak==0:return None
    x=x/peak
    a,b=(np.fft.rfft((s-s.mean())*np.hanning(SIZE)) for s in (x[:SIZE],x[HOP:]))
    k=round(candidate_hz*SIZE/RATE)
    ea,eb=np.sum(np.abs(a)**2),np.sum(np.abs(b)**2)
    if min(ea,eb)<=np.finfo(float).eps or min(abs(a[k]),abs(b[k]))<=np.finfo(float).eps:return None
    center=k*RATE/SIZE
    error=np.angle(b[k]*np.conj(a[k])*np.exp(-2j*np.pi*k*HOP/SIZE))
    hz=center+error*RATE/(2*np.pi*HOP)
    return {"candidate_hz":float(candidate_hz),"local_frequency_hz":float(hz),
            "bin_hz":center,"bin_power_fraction":float(min(abs(a[k])**2/ea,abs(b[k])**2/eb)),
            "alias_half_width_hz":RATE/(2*HOP),"identity":"NOT_ASSESSED","selected_f0":None}
