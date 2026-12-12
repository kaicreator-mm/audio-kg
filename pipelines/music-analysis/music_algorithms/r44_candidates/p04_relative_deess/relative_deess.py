"""Offline ratio-gated split-band de-esser; synthetic research only."""
from dataclasses import dataclass
from functools import lru_cache
import math
import numpy as np
from scipy.signal import firwin, fftconvolve, lfilter

RATE=48000
TAPS=513

@dataclass(frozen=True)
class Settings:
    absolute_db: float=-36.
    relative_db: float=-8.
    ratio: float=4.
    max_cut_db: float=12.
    detector_ms: float=8.
    attack_ms: float=3.
    release_ms: float=60.


def _number(v, lo, hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not math.isfinite(v) or not lo<=v<=hi:
        raise ValueError('parameter outside supported range')
    return float(v)


def _validate(x,s):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 4096<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError('normalized finite mono float32 48k; 4096..480000 frames')
    if not isinstance(s,Settings): raise ValueError('Settings required')
    return Settings(*[_number(getattr(s,k),lo,hi) for k,lo,hi in [('absolute_db',-60,-6),('relative_db',-30,12),('ratio',1,10),('max_cut_db',0,18),('detector_ms',2,30),('attack_ms',1,20),('release_ms',10,300)]])

@lru_cache(maxsize=1)
def _filter():
    h=firwin(TAPS,[4500,10000],pass_zero=False,fs=RATE,window=('kaiser',8.))
    h.setflags(write=False)
    return h


def _split(x):
    z=x.astype(np.float64)
    b=fftconvolve(z,_filter(),mode='same')
    return z,b,z-b


def _envelope(b,s):
    a=-math.expm1(-1/(RATE*s.detector_ms/1000))
    return 10*np.log10(np.maximum(lfilter([a],[1,a-1],b*b),1e-30))


def _smooth(target,s):
    a=-math.expm1(-1/(RATE*s.attack_ms/1000)); r=-math.expm1(-1/(RATE*s.release_ms/1000))
    state=0.; out=np.empty_like(target)
    for start in range(0,len(target),65536):
        for i,t in enumerate(target[start:start+65536].tolist(),start):
            state+=(a if t>state else r)*(t-state); out[i]=state
    return out


def render(x,settings=Settings()):
    """Explicit band-energy gate, not phoneme recognition. Centered FIR context 256.

    No gain makeup, automatic normalization, or fallback. Fresh state each call.
    Returns (same-geometry samples, diagnostic receipt); invalid input raises.
    """
    s=_validate(x,settings)
    def rec(status,peak=0.,gate=0):
        return dict(state=status,max_reduction_db=float(peak),gate_frames=int(gate),band_hz=[4500,10000],context_frames=256,quality='NOT_ASSESSED',execution_authority=False)
    if s.ratio==1 or s.max_cut_db==0: return x.copy(),rec('IDENTITY')
    z,b,res=_split(x)
    level=_envelope(b,s); relative=level-_envelope(res,s)
    excess=np.maximum(0,np.minimum(level-s.absolute_db,relative-s.relative_db))
    target=np.minimum(s.max_cut_db,(1-1/s.ratio)*excess)
    gate=np.count_nonzero(target>0)
    if not gate: return x.copy(),rec('IDENTITY')
    reduction=_smooth(target,s); y=z+b*(10**(-reduction/20)-1)
    peak=reduction.max()
    if not np.isfinite(y).all() or np.max(np.abs(y))>1: return x.copy(),rec('ABSTAIN_RANGE',peak,gate)
    return y.astype(np.float32),rec('RENDERED',peak,gate)
