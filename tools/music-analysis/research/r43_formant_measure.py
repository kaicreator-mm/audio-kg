"""Independent fixed-clock LPC pole measurement; not formant/phoneme truth."""
import hashlib
import importlib.metadata
import math
import numpy as np
from music_algorithms.resampling import resample_pcm

RATE = 48000
HALF = 960
ORDER = 16


def _geometry(frames, ticks, bands):
    if type(frames) is not int or not 1920 <= frames <= 720000:
        raise ValueError("bounded clock")
    if (type(ticks) is not tuple or not 1 <= len(ticks) <= 750
            or any(type(t) is not int or t % 3 or not HALF <= t <= frames-HALF for t in ticks)
            or any(b-a < HALF for a,b in zip(ticks,ticks[1:]))):
        raise ValueError("frozen frame centers")
    if type(bands) is not tuple or not 1 <= len(bands) <= 5:
        raise ValueError("frozen formant bands")
    last = 0
    for lo,hi in bands:
        if not (type(lo) is int and type(hi) is int and last <= lo < hi <= 5000 and lo >= 150):
            raise ValueError("ordered disjoint bands")
        last = hi


def measure(pcm, ticks, bands):
    """Burg LPC on 40 ms 16 kHz frames, independent of candidate harmonic fit."""
    if (type(pcm) is not np.ndarray or pcm.dtype != np.dtype('<f4') or pcm.ndim != 1
            or not np.isfinite(pcm).all() or np.any(abs(pcm)>1)):
        raise ValueError("normalized mono PCM")
    _geometry(len(pcm), ticks, bands)
    import librosa
    x, recipe = resample_pcm(pcm[:,None], RATE, 16000)
    rows = {}
    for t in ticks:
        v = x[(t-HALF)//3:(t+HALF)//3,0].astype(float)
        v -= v.mean()
        if np.sqrt(np.mean(v*v)) < 1e-5:
            rows[t] = {"state":"ABSTAIN_SILENCE","hz":None}; continue
        v = v * np.hamming(len(v))
        try:
            a = librosa.lpc(v, order=ORDER)
            if not np.isfinite(a).all(): raise FloatingPointError("LPC")
            roots = np.roots(a)
        except (FloatingPointError, np.linalg.LinAlgError):
            rows[t] = {"state":"FAILED_FIT","hz":None}; continue
        poles = [(float(np.angle(z)*16000/(2*np.pi)),float(-16000*np.log(abs(z))/np.pi))
                 for z in roots if z.imag>0 and 0<abs(z)<1]
        choices = [[f for f,bw in poles if lo<=f<hi and 30<=bw<=500] for lo,hi in bands]
        if any(len(c)!=1 for c in choices):
            rows[t] = {"state":"ABSTAIN_POLES","hz":None}; continue
        rows[t] = {"state":"MEASURED","hz":tuple(c[0] for c in choices)}
    return dict(pcm_sha256=hashlib.sha256(pcm.tobytes()).hexdigest(), frames=len(pcm),rate=RATE,
                ticks=ticks,bands=bands,rows=rows,method="BURG_LPC_16K_40MS_ORDER16",
                librosa=importlib.metadata.version("librosa"),resampling=recipe,truth="NOT_ESTABLISHED")


def score(frames, ticks, bands, truth, measured):
    """Fixed frame denominator; missing/ambiguous poles cannot improve complete MAE."""
    _geometry(frames,ticks,bands)
    if set(truth)!=set(ticks) or set(measured)!=set(ticks):
        raise ValueError("exact reference and outcome frame set")
    counts=dict(known=0,unassessed=0,measured=0,abstained=0,failed=0)
    outcomes={st:0 for st in ("MEASURED","ABSTAIN_SILENCE","ABSTAIN_POLES","FAILED_FIT")}
    errors=[]
    def valid(hz):
        return (type(hz) is tuple and len(hz)==len(bands) and
                all(type(f) in (int,float) and math.isfinite(f) and lo<=f<hi for f,(lo,hi) in zip(hz,bands)))
    for t in ticks:
        r,p=truth[t],measured[t]
        if set(p)!={'state','hz'}:raise ValueError("invalid measurement fields")
        st,hz=p['state'],p['hz']
        if st not in ("MEASURED","ABSTAIN_SILENCE","ABSTAIN_POLES","FAILED_FIT") or (not valid(hz) if st=="MEASURED" else hz is not None):
            raise ValueError("invalid measurement")
        outcomes[st]+=1
        if r is None:
            counts['unassessed']+=1;continue
        if not valid(r):raise ValueError("invalid supplied truth")
        counts['known']+=1
        if st=="MEASURED":
            counts['measured']+=1
            errors.extend(abs(1200*(math.log2(f)-math.log2(g))) for f,g in zip(hz,r))
        elif st=="FAILED_FIT":counts['failed']+=1
        else:counts['abstained']+=1
    mae=float(np.mean(errors)) if errors else None
    return dict(expected_frames=len(ticks),**counts,outcome_counts=outcomes,observed_mae_cents=mae,
                complete_mae_cents=mae if counts['measured']==counts['known'] else None,
                quality="NOT_ASSESSED")
