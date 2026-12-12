"""Bounded short-note candidate observation, not independent target truth or rendering."""
import hashlib
import math
import numpy as np
from scipy.signal import correlate, find_peaks

RATE = 48000
FRAME = 3072
HOP = 768
MIN = 6144
MAX = 24000


def _supports(n, supports):
    if type(n) is not int or not MIN <= n <= 30*RATE:
        raise ValueError('bounded source clock')
    if type(supports) is not tuple or not 1 <= len(supports) <= 234:
        raise ValueError('explicit support tuple')
    last = 0
    for span in supports:
        if type(span) is not tuple or len(span) != 2:
            raise ValueError('support pair')
        a, b = span
        if (type(a) is not int or type(b) is not int or
                not last <= a < b <= n or not MIN <= b-a <= MAX):
            raise ValueError('disjoint 128–500ms supports')
        last = b


def _frame(v):
    v = v.astype(np.float64)
    v -= v.mean()
    if np.sqrt(np.mean(v*v)) < .005:
        return 'ABSTAIN_LOW_ENERGY', None, None
    # Normalized overlapping-lag autocorrelation; no zero-padding bias.
    ac = correlate(v, v, mode='full', method='fft')[len(v)-1:len(v)+601]
    e = np.r_[0., np.cumsum(v*v)]
    lags = np.arange(len(ac))
    den = np.sqrt(np.maximum(e[len(v)-lags]*(e[-1]-e[lags]), 1e-30))
    ac /= den
    peaks, = (find_peaks(ac)[0],)
    peaks = [int(k) for k in peaks if 79 <= k <= 601 and ac[k] >= .8]
    if not peaks:
        return 'ABSTAIN_PERIODICITY', None, None
    best = max(ac[k] for k in peaks)
    k = next(k for k in peaks if ac[k] >= best-.035)
    a, b, c = ac[k-1:k+2]
    curvature = a-2*b+c
    lag = k + (float(np.clip(.5*(a-c)/curvature, -.5, .5)) if curvature < -1e-12 else 0.)
    h = RATE/lag
    if not 80 <= h <= 600:
        return 'ABSTAIN_RANGE', None, float(ac[k])
    # Check a real fundamental component and refine from phase advance in
    # two overlapping windows, unwrapping near the independent period guess.
    w = np.hanning(2048)
    t = np.arange(len(w), dtype=float)
    carrier = np.exp(-2j*np.pi*h*t/RATE)
    z0 = np.dot(v[:2048]*w, carrier)
    z1 = np.dot(v[768:2816]*w, carrier)
    if min(abs(z0), abs(z1)) < .08*np.sqrt(np.mean(v*v))*w.sum():
        return 'ABSTAIN_WEAK_FUNDAMENTAL', None, float(ac[k])
    phase = float(np.angle(z1*np.conj(z0)))
    cycles = phase/(2*np.pi)
    cycles += round(h*768/RATE-cycles)
    refined = cycles*RATE/768
    if not 80 <= refined <= 600 or abs(1200*math.log2(refined/h)) > 25:
        return 'ABSTAIN_PHASE_DISAGREEMENT', None, float(ac[k])
    return 'OBSERVED', refined, float(ac[k])


def observe(pcm, supports):
    """Each declared span has one outcome; no subdivision into note events."""
    if (type(pcm) is not np.ndarray or pcm.dtype != np.dtype('<f4') or pcm.ndim != 1
            or not np.isfinite(pcm).all() or np.any(abs(pcm)>1)):
        raise ValueError('normalized mono48k PCM')
    _supports(len(pcm), supports)
    source = np.frombuffer(pcm.tobytes(), dtype='<f4')
    rows = []
    for a,b in supports:
        ticks = tuple(range(a+FRAME//2, b-FRAME//2+1, HOP))
        points = []
        for t in ticks:
            state, hz, corr = _frame(source[t-FRAME//2:t+FRAME//2])
            points.append(dict(tick=t, state=state, hz=hz, correlation=corr))
        center = None
        state = 'ABSTAIN_INCOMPLETE'
        if all(p['state']=='OBSERVED' for p in points):
            midis = [69+12*math.log2(p['hz']/440) for p in points]
            med = float(np.median(midis))
            if max(abs(m-med) for m in midis) <= .35:
                center, state = med, 'OBSERVED'
            else:
                state = 'ABSTAIN_UNSTABLE'
        rows.append(dict(support=(a,b), state=state, center_midi=center, points=points))
    return dict(rate=RATE, frames=len(source), input_sha256=hashlib.sha256(source.tobytes()).hexdigest(),
                supports=supports, rows=rows, centers=tuple(r['center_midi'] for r in rows),
                expected_spans=len(supports), observed_spans=sum(r['state']=='OBSERVED' for r in rows),
                renderer='NOT_RUN', truth='NOT_ESTABLISHED', quality='NOT_ASSESSED',
                execution_authority=False, actual_dev_pairs=0)
