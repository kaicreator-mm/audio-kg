"""Isolated P04 engineering prototype; no registry or execution authorization.
Offline feed-forward causal sliding-peak detector with linked-channel gain.
"""
from dataclasses import dataclass
import math
import numpy as np
from scipy.ndimage import maximum_filter1d

RATE = 48000
MAX_FRAMES = 60 * RATE

@dataclass(frozen=True)
class Settings:
    threshold_db: float = -18.0
    ratio: float = 4.0
    knee_db: float = 6.0
    attack_ms: float = 5.0
    release_ms: float = 100.0
    hold_ms: float = 5.0


def _number(v, lo, hi, name):
    if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, float, np.integer, np.floating)) or not math.isfinite(v) or not lo <= v <= hi:
        raise ValueError(name)
    return float(v)


def _validate(x, sample_rate, settings):
    if isinstance(sample_rate, (bool, np.bool_)) or not isinstance(sample_rate, (int, np.integer)) or sample_rate != RATE:
        raise ValueError('sample rate must be 48000')
    if not isinstance(x, np.ndarray) or x.dtype != np.float32 or x.ndim not in (1, 2) or (x.ndim == 2 and x.shape[1] not in (1, 2)) or not 1 <= len(x) <= MAX_FRAMES:
        raise ValueError('normalized float32 mono/stereo frames')
    if not np.isfinite(x).all() or np.max(np.abs(x)) > 1:
        raise ValueError('input range')
    if not isinstance(settings, Settings):
        raise ValueError('settings')
    return Settings(*[_number(getattr(settings, k), lo, hi, k) for k, lo, hi in [('threshold_db', -60, 0), ('ratio', 1, 20), ('knee_db', 0, 18), ('attack_ms', .1, 100), ('release_ms', 5, 1000), ('hold_ms', 0, 20)]])


def _target(detector, s):
    over = 20 * np.log10(np.maximum(detector, 1e-15)) - s.threshold_db
    slope = 1 - 1/s.ratio
    if s.knee_db == 0:
        return slope*np.maximum(over, 0)
    half = s.knee_db/2
    return slope*np.where(over <= -half, 0, np.where(over >= half, over, (over+half)**2/(2*s.knee_db)))


def _ballistics(target, s):
    a = -math.expm1(-1/(RATE*s.attack_ms/1000))
    r = -math.expm1(-1/(RATE*s.release_ms/1000))
    # Switch in dB reduction domain: rising reduction is attack, falling release.
    out = np.empty(len(target), dtype=np.float64)
    state = 0.0
    # Convert bounded chunks instead of allocating a Python float for every frame.
    # State is carried across chunks; the scalar recurrence is unchanged.
    for start in range(0, len(target), 65536):
        for i, val in enumerate(target[start:start+65536].tolist(), start):
            state += (a if val > state else r)*(val-state)
            out[i] = state
    return out


def compress(x, sample_rate=RATE, settings=Settings()):
    """Return (samples, receipt). No makeup gain, no output clipping, no limiter.

    Each call starts from unity. Causal trailing window, no lookahead. No
    continuity guarantee across separately called chunks. In-memory only.
    """
    s = _validate(x, sample_rate, settings)
    if s.ratio == 1:
        return x.copy(), _receipt('IDENTITY_RATIO', 0., 0, 1)
    peak = np.abs(x.astype(np.float64))
    if x.ndim == 2:
        peak = peak.max(axis=1)
    # Odd window length ensures exact causal placement with origin=half.
    size = max(1, int(round(s.hold_ms * RATE/1000)))
    if size % 2 == 0:
        size += 1
    if size > 1:
        peak = maximum_filter1d(peak, size=size, origin=size//2, mode='constant', cval=0.)
    target = _target(peak, s)
    if not np.any(target > 0):
        return x.copy(), _receipt('IDENTITY_BELOW_KNEE', 0., 0, size)
    reduction = _ballistics(target, s)
    gain = np.power(10., -reduction/20.)
    y = (x * (gain if x.ndim == 1 else gain[:,None])).astype(np.float32)
    if not np.isfinite(y).all() or np.any(np.abs(y)>np.abs(x)):
        raise RuntimeError('attenuation-only invariant')
    return y, _receipt('RENDERED', float(reduction.max()), int(np.count_nonzero(reduction>1e-6)), size)


def _receipt(state, max_gr, active, window):
    return {'route':'causal_sliding_peak_linked_soft_knee','state':state,'max_gain_reduction_db':max_gr,'active_frames':active,'detector_window_frames':window,'lookahead_frames':0,'latency_frames':0,'true_peak':'NOT_MEASURED','quality':'NOT_ASSESSED','execution_authority':False}
