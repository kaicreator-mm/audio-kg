"""Explicit-span low-frequency attenuation; source-free offline candidate."""
from dataclasses import dataclass
import numpy as np
from scipy import signal

SR = 48000
TAPS = 1025
HALF = TAPS//2
FADE = 240

@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str


def _validate(x, spans, cut_db, cutoff_hz):
    if not isinstance(x,np.ndarray) or x.ndim!=1 or x.dtype!=np.float32 or not 4096<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError('normalized finite mono float32 48k, 4096–480000 frames')
    for v,lo,hi in ((cut_db,0,18),(cutoff_hz,120,220)):
        if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi:
            raise ValueError('parameter out of range')
    if not isinstance(spans,(list,tuple)) or len(spans)>32:
        raise ValueError('0–32 explicit spans required')
    last=HALF
    for span in spans:
        if not isinstance(span,(list,tuple)) or len(span)!=2 or any(isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,np.integer)) for v in span):
            raise ValueError('integer frame pairs required')
        a,b=span
        if a<last or b>len(x)-HALF or not 960<=b-a<=24000:
            raise ValueError('sorted nonoverlapping 20–500ms spans with 512-frame context')
        last=b


def _render(x, spans, cut_db, cutoff_hz, *, full):
    _validate(x,spans,cut_db,cutoff_hz)
    if not spans or cut_db==0:
        return Result(x.copy(),'IDENTITY','NEUTRAL')
    h=signal.firwin(TAPS,cutoff_hz,fs=SR,window=('kaiser',8.0))
    scale=1-10**(-cut_db/20)
    fade=.5-.5*np.cos(np.linspace(0,np.pi,FADE))
    y=x.copy()
    low_all=signal.fftconvolve(x.astype(np.float64),h,mode='same') if full else None
    for a,b in spans:
        low=low_all[a:b] if full else signal.fftconvolve(x[a-HALF:b+HALF].astype(np.float64),h,mode='valid')
        w=np.ones(b-a); w[:FADE]=fade; w[-FADE:]=fade[::-1]
        edit=x[a:b].astype(np.float64)-scale*w*low
        if not np.isfinite(edit).all() or np.max(np.abs(edit))>1:
            return Result(x.copy(),'ABSTAIN','OUTPUT_RANGE')
        y[a:b]=edit.astype(np.float32)
    return Result(y,'RENDERED','OK')


def render(x, spans, cut_db=12, cutoff_hz=180):
    """Caller-owned spans only. Exact outside-span copy; no event inference."""
    return _render(x,spans,cut_db,cutoff_hz,full=False)


def full_reference(x, spans, cut_db=12, cutoff_hz=180):
    """Same law, full-buffer filtering; computational comparator only."""
    return _render(x,spans,cut_db,cutoff_hz,full=True)
