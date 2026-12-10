"""Bounded real-reference observer for the existing source replay; no adoption."""
import bisect
import hashlib
import numpy as np
from music_algorithms.vocal_harmonic_envelope_quality import assess
from music_algorithms.vocal_harmonic_envelope import SIZE, RATE

GROUP = 6 * SIZE
MAX_SAMPLES = 8 * RATE


def measure(pcm, pitch_rows, *, assessor=assess):
    """Fixed nonoverlapping groups; model ticks are approximate center samples."""
    x = np.asarray(pcm)
    if x.ndim != 1 or not 0 < len(x) <= MAX_SAMPLES or not np.isfinite(x).all() or np.max(np.abs(x)) > 1:
        raise ValueError('bounded normalized role PCM')
    if not isinstance(pitch_rows, list) or not 0 < len(pitch_rows) <= 2000:
        raise ValueError('pitch rows')
    ticks = []
    for tick, hz in pitch_rows:
        if type(tick) is not int or not 0 <= tick < len(x) or (ticks and tick <= ticks[-1]) or not np.isfinite(hz) or hz < 0:
            raise ValueError('pitch clock')
        ticks.append(tick)
    rows = []
    for start in range(0, len(x)-GROUP+1, GROUP):
        centers = [start+j*SIZE+SIZE//2 for j in range(6)]
        pitches = []; matched = []
        for c in centers:
            j = bisect.bisect_left(ticks,c)
            near = min(range(max(0,j-1),min(len(ticks),j+1)), key=lambda k:(abs(ticks[k]-c),ticks[k]))
            hz = pitch_rows[near][1]
            matched.append(ticks[near] if abs(ticks[near]-c)<=128 else None)
            pitches.append(float(hz) if matched[-1] is not None and 65<=hz<=1200 else None)
        row = dict(relative_start=start,relative_end_exclusive=start+GROUP,frame_centers=centers,pitch_ticks=matched,pitches_hz=pitches,state='UNKNOWN_PITCH_OR_SUPPORT',diagnostic=None)
        if all(h is not None for h in pitches):
            q=assessor(x[start:start+GROUP].reshape(6,SIZE),pitches)
            if q is not None:
                row.update(state='DESCRIPTIVE_CANDIDATE',diagnostic=q)
        rows.append(row)
    return dict(relative_rate=RATE,samples=len(x),group_samples=GROUP,groups=rows,tail_samples=len(x)%GROUP,scope='DESCRIPTIVE_ONLY_NOT_SOURCE_OR_STATIONARITY_TRUTH')


def pinned_role(raw, expected_sha):
    if len(raw)!=8*44100*8 or hashlib.sha256(raw).hexdigest()!=expected_sha:
        raise ValueError('role bytes or digest')
    x=np.frombuffer(raw,dtype='<f4').reshape(-1,2)
    if not np.isfinite(x).all():raise ValueError('nonfinite role')
    return x
