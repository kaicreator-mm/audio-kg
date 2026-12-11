"""Independent short-support pYIN proxy; no musical truth or execution authority."""
import hashlib
import importlib.metadata
import math
import numpy as np
from music_algorithms.resampling import resample_pcm

RATE = 48000
FRAME = 2048
HOP = 512
MIN = 3 * FRAME
MAX = RATE


def expected_ticks(frames, supports):
    if type(frames) is not int or not MIN <= frames <= 30 * RATE:
        raise ValueError("bounded source clock")
    if type(supports) is not tuple or not 1 <= len(supports) <= 234:
        raise ValueError("explicit frozen supports")
    last = 0
    ticks = []
    for w in supports:
        if type(w) is not tuple or len(w) != 2:
            raise ValueError("support pair")
        a, b = w
        if (type(a) is not int or type(b) is not int or a % 3 or b % 3
                or not last <= a < b <= frames or not MIN <= b-a <= MAX):
            raise ValueError("aligned disjoint complete supports")
        ticks.extend(a + 3 * (FRAME//2 + i*HOP)
                     for i in range(1 + ((b-a)//3-FRAME)//HOP))
        last = b
    return tuple(ticks)


def measure(pcm, supports):
    if (type(pcm) is not np.ndarray or pcm.dtype != np.dtype('<f4') or pcm.ndim != 1
            or not np.isfinite(pcm).all() or np.any(abs(pcm)>1)):
        raise ValueError("normalized mono48k PCM")
    ticks = expected_ticks(len(pcm), supports)
    import librosa
    x, recipe = resample_pcm(pcm[:,None], RATE, 16000)
    rows = {}
    for a,b in supports:
        ts = expected_ticks(len(pcm), ((a,b),))
        hz, voiced, _ = librosa.pyin(x[a//3:b//3,0], sr=16000, fmin=65, fmax=1200,
                                    frame_length=FRAME, hop_length=HOP, center=False)
        hz, voiced = np.asarray(hz), np.asarray(voiced)
        if (hz.shape != (len(ts),) or voiced.shape != hz.shape or voiced.dtype != np.bool_
                or not np.isfinite(hz[voiced]).all() or np.any(hz[voiced] <= 0)):
            raise ValueError("unexpected pYIN output; fail entire measurement")
        rows.update((t,float(f) if v else None) for t,f,v in zip(ts,hz,voiced))
    if tuple(rows)!=ticks:
        raise ValueError("frame accounting")
    return dict(pcm_sha256=hashlib.sha256(pcm.tobytes()).hexdigest(), frames=len(pcm), rate=RATE,
                supports=supports, rows=rows, method="SHORT_SUPPORT_PYIN_PROXY",
                librosa=importlib.metadata.version("librosa"), resampling=recipe,
                truth="NOT_ESTABLISHED_BY_ESTIMATOR")


def score(frames, supports, truth, measured):
    """None measured means unvoiced; missing IDs fail, not a dropped frame."""
    ticks = expected_ticks(frames,supports)
    if set(truth)!=set(ticks) or set(measured)!=set(ticks):
        raise ValueError("exact frozen frame set")
    counts = dict(known_voiced=0,known_unvoiced=0,unassessed=0,matched_voiced=0,
                  missed_voiced=0,false_voiced=0,correct_unvoiced=0)
    errors=[]
    for t in ticks:
        r,p=truth[t],measured[t]
        if r is not None and (type(r) not in (int,float) or not math.isfinite(r) or r<0):
            raise ValueError("invalid reference Hz")
        if p is not None and (type(p) not in (int,float) or not math.isfinite(p) or p<=0):
            raise ValueError("invalid measured Hz")
        if r is None:counts['unassessed']+=1
        elif r==0:
            counts['known_unvoiced']+=1
            counts['false_voiced' if p is not None else 'correct_unvoiced']+=1
        else:
            counts['known_voiced']+=1
            if p is None:counts['missed_voiced']+=1
            else:
                counts['matched_voiced']+=1
                errors.append(abs(1200*(math.log2(p)-math.log2(r))))
    median=float(np.median(errors)) if errors else None
    return dict(expected_frames=len(ticks),**counts,observed_median_cents=median,
                complete_voiced_median_cents=median if not counts['missed_voiced'] else None,
                quality="NOT_ASSESSED")
