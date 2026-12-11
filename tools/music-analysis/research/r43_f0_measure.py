"""Fixed-clock independent pYIN measurement, not independent musical truth.

Reuse the existing pYIN and whole-stream resampling recipes. No renderer,
source acquisition, execution authority or natural-target inference here.
"""
import hashlib
import importlib.metadata
import math
import numpy as np
from music_algorithms.pitch_frames import pyin_frames
from music_algorithms.resampling import resample_pcm

RATE = 48000
WINDOW = 48000
FRAME = 2048
HOP = 512
TICKS = tuple(3 * (FRAME // 2 + i * HOP) for i in range(28))


def expected_ticks(frames, starts):
    if type(frames) is not int or not WINDOW <= frames <= 30 * RATE:
        raise ValueError("bounded source clock")
    if type(starts) is not tuple or not 1 <= len(starts) <= 30:
        raise ValueError("explicit frozen window starts")
    last = 0
    for a in starts:
        if type(a) is not int or a % 3 or not last <= a <= frames - WINDOW:
            raise ValueError("aligned disjoint complete windows required")
        last = a + WINDOW
    return tuple(a + t for a in starts for t in TICKS)


def measure(pcm, starts):
    """No target input; exact 48k frame centers, no padded partial windows."""
    if (type(pcm) is not np.ndarray or pcm.dtype != np.dtype("<f4")
            or pcm.ndim != 1 or not np.isfinite(pcm).all()
            or np.any(np.abs(pcm) > 1)):
        raise ValueError("normalized float32 mono PCM")
    ticks = expected_ticks(len(pcm), starts)
    x, recipe = resample_pcm(pcm[:, None], RATE, 16000)
    rows = {}
    for a in starts:
        hz, mask = pyin_frames(x[a // 3:a // 3 + 16000, 0], 16000)
        hz, mask = np.asarray(hz), np.asarray(mask)
        if (hz.shape != (28,) or mask.shape != (28,) or mask.dtype != np.bool_
                or not np.isfinite(hz[mask]).all() or np.any(hz[mask] <= 0)):
            raise ValueError("unexpected pYIN frame geometry")
        rows.update((a + t, float(f) if v else None) for t, f, v in zip(TICKS, hz, mask))
    if tuple(rows) != ticks:
        raise ValueError("frame accounting")
    return dict(source_sha256=hashlib.sha256(pcm.tobytes()).hexdigest(),
                frames=len(pcm), rate=RATE, starts=starts, rows=rows,
                method="FIXED_PYIN_PROXY", librosa=importlib.metadata.version("librosa"),
                resampling=recipe, truth="NOT_ESTABLISHED_BY_ESTIMATOR")


def score(frames, starts, truth, measured):
    """Truth Hz>0, 0=known unvoiced, None=unassessed; measured None=unvoiced.

    Missing frame IDs are errors. Observed-only error is diagnostic; complete
    voiced error is unavailable if even one known voiced frame is unmeasured.
    This does not establish the provenance/independence of supplied truth.
    """
    ticks = expected_ticks(frames, starts)
    if set(truth) != set(ticks) or set(measured) != set(ticks):
        raise ValueError("exact frozen frame identities")
    counts = dict(known_voiced=0, known_unvoiced=0, unassessed=0,
                  matched_voiced=0, missed_voiced=0, false_voiced=0, correct_unvoiced=0)
    errors = []
    for tick in ticks:
        r, p = truth[tick], measured[tick]
        if r is not None and (type(r) not in (float, int) or not math.isfinite(r) or r < 0):
            raise ValueError("invalid reference Hz")
        if p is not None and (type(p) not in (float, int) or not math.isfinite(p) or p <= 0):
            raise ValueError("invalid measured Hz")
        if r is None:
            counts["unassessed"] += 1
        elif r == 0:
            counts["known_unvoiced"] += 1
            counts["false_voiced" if p is not None else "correct_unvoiced"] += 1
        else:
            counts["known_voiced"] += 1
            if p is None:
                counts["missed_voiced"] += 1
            else:
                counts["matched_voiced"] += 1
                errors.append(abs(1200 * (math.log2(p) - math.log2(r))))
    median = float(np.median(errors)) if errors else None
    return dict(expected_frames=len(ticks), **counts, observed_median_cents=median,
                complete_voiced_median_cents=median if not counts["missed_voiced"] else None,
                quality="NOT_ASSESSED")
