"""Bounded descriptor selection from an existing pYIN frame mask.

No pitch recomputation or singer identity inference. Frame geometry is the
existing one-second 16 kHz pYIN recipe (2048/512, center=False).
"""
import numpy as np
from music_algorithms.timbre import frequency_group_descriptor


def select(samples, voiced):
    """Return descriptor and half-open support interval, or (None, None)."""
    x = np.asarray(samples)
    v = np.asarray(voiced)
    if (x.shape != (16000,) or not np.isfinite(x).all()
            or v.shape != (28,) or v.dtype != np.bool_):
        raise ValueError("one-second PCM and exact pYIN frame mask required")
    if v.mean() < .5:
        return None, None
    indices = np.flatnonzero(v)
    start = int(indices[(len(indices) - 1) // 2]) * 512
    end = start + 2048
    descriptor = frequency_group_descriptor(x[start:end])
    if not np.isfinite(descriptor).all() or not np.any(descriptor > 0):
        return None, None
    return descriptor, (start, end)
