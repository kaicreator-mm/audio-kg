"""Offline complementary FIR three-band linked RMS compression prototype."""
from dataclasses import dataclass
import math
import numpy as np
from scipy.signal import firwin, fftconvolve, lfilter

RATE=48000
TAPS=1025
MAX_FRAMES=480000

@dataclass(frozen=True)
class Band:
    threshold_db: float=-24.
    ratio: float=1.

@dataclass(frozen=True)
class Settings:
    bands: tuple=(Band(), Band(), Band())
    attack_ms: float=10.
    release_ms: float=100.
    detector_ms: float=20.


def number(v, lo, hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not math.isfinite(v) or not lo<=v<=hi:
        raise ValueError('parameter out of bounds')
    return float(v)


def validate(x,s):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim not in (1,2) or (x.ndim==2 and x.shape[1] not in (1,2)) or not 4096<=len(x)<=MAX_FRAMES or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError('normalized 48k float32 mono/stereo, 4096..480000 frames')
    if not isinstance(s,Settings) or not isinstance(s.bands,tuple) or len(s.bands)!=3 or not all(isinstance(b,Band) for b in s.bands):
        raise ValueError('three Band settings required')
    return Settings(tuple(Band(number(b.threshold_db,-60,0),number(b.ratio,1,20)) for b in s.bands),number(s.attack_ms,1,100),number(s.release_ms,10,1000),number(s.detector_ms,5,100))


def split(x, active=(True, True, True)):
    """Centered FIR. Compute only needed crossover filters; all bands sum to input."""
    v=x.astype(np.float64)
    def lp(hz):
        h=firwin(TAPS,hz,fs=RATE,window=('kaiser',8.0))
        return fftconvolve(v,h if v.ndim==1 else h[:,None],mode='same',axes=0)
    lo=lp(400) if active[0] or active[1] else None
    lm=lp(4000) if active[1] or active[2] else None
    return lo if active[0] else None, lm-lo if active[1] else None, v-lm if active[2] else None


def gain(band,b,s):
    power=band**2
    if band.ndim==2: power=power.max(axis=1)
    a=-math.expm1(-1/(RATE*s.detector_ms/1000))
    rms2=lfilter([a],[1.,a-1.],power)
    target=(1-1/b.ratio)*np.maximum(10*np.log10(np.maximum(rms2,1e-30))-b.threshold_db,0)
    attack=-math.expm1(-1/(RATE*s.attack_ms/1000)); release=-math.expm1(-1/(RATE*s.release_ms/1000))
    state=0.; reduction=np.empty(len(target))
    for start in range(0,len(target),65536):
        for i,t in enumerate(target[start:start+65536].tolist(),start):
            state+=(attack if t>state else release)*(t-state)
            reduction[i]=state
    return 10**(-reduction/20),float(reduction.max())


def render(x,settings=Settings()):
    """Return (PCM, receipt); source unchanged on neutral or range abstention.

    Fixed 48k rate; offline, centered crossover (512 frames both sides),
    fresh detector state per call. No makeup, clipping, limiter or runtime grant.
    """
    s=validate(x,settings)
    def receipt(status, reductions):
        return dict(state=status,route='complementary_fir_three_band_rms',band_max_reduction_db=reductions,crossover_hz=[400,4000],context_frames=512,quality='NOT_ASSESSED',true_peak='NOT_MEASURED',execution_authority=False)
    if all(b.ratio==1 for b in s.bands): return x.copy(),receipt('IDENTITY',[0.]*3)
    # Apply only changed band deltas: exact untouched source in neutral cases.
    y=x.astype(np.float64); reductions=[]
    for part,b in zip(split(x, tuple(b.ratio!=1 for b in s.bands)),s.bands):
        if b.ratio==1: reductions.append(0.); continue
        g,r=gain(part,b,s); reductions.append(r)
        if r>0: y+=part*((g-1) if x.ndim==1 else (g-1)[:,None])
    if max(reductions)==0: return x.copy(),receipt('IDENTITY',reductions)
    if not np.isfinite(y).all() or np.max(np.abs(y))>1: return x.copy(),receipt('ABSTAIN_RANGE',reductions)
    return y.astype(np.float32),receipt('RENDERED',reductions)
