"""Bounded real-cepstral envelope evidence (source-filter inspired, not vocal identity)."""
import numpy as np

RATE = 16000
SIZE = 2048

def describe(samples, cutoff_ms=1.5):
    """Return normalized low-quefrency log-magnitude envelope and residual.
    Fixed frame geometry, no formant or F0 ground truth. Nonunique factorization.
    """
    x = np.asarray(samples, dtype=float)
    if x.shape != (SIZE,) or not np.isfinite(x).all() or not np.isfinite(cutoff_ms) or not .5 <= cutoff_ms <= 3:
        raise ValueError("invalid frame or lifter")
    peak = np.max(np.abs(x))
    if peak == 0:
        return None
    x = x/peak
    y = (x-x.mean())*np.hanning(SIZE)
    if np.linalg.norm(y) <= np.finfo(float).eps:
        return None
    mag = np.abs(np.fft.rfft(y))
    logmag = np.log(np.maximum(mag/mag.max(), 1e-8))
    logmag -= logmag.mean()
    c = np.fft.irfft(logmag, n=SIZE)
    k = round(cutoff_ms*RATE/1000)
    low = np.zeros_like(c)
    low[:k+1] = c[:k+1]
    low[-k:] = c[-k:]
    env = np.fft.rfft(low).real
    residual = logmag-env
    freq = np.fft.rfftfreq(SIZE, 1/RATE)
    grid = np.arange(250, 4001, 250)
    return {"grid_hz":grid.tolist(),"log_envelope":np.interp(grid,freq,env).tolist(),
            "envelope_rms":float(np.sqrt(np.mean(env**2))),
            "residual_rms":float(np.sqrt(np.mean(residual**2))),
            "cutoff_ms":cutoff_ms,"identity":"NOT_ASSESSED"}
