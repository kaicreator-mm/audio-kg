"""Explicit-span breath level control; offline candidate, no event inference."""
from dataclasses import dataclass
import numpy as np

SR = 48000
FADE = 480

@dataclass(frozen=True)
class Event:
    start: int
    end: int
    target_dbfs: float


def render(x, events, max_cut_db=18.):
    """Attenuate each event toward its measured central RMS target.

    Use a common gain across channels, with fixed 10ms cosine dB fades.
    Never boost, infer event identity, or change samples outside explicit spans.
    Target is RMS over the central plateau, not LUFS or isolated breath level.
    """
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim not in (1,2) or not 1920<=len(x)<=480000 or (x.ndim==2 and x.shape[1] not in (1,2)):
        raise ValueError('48k float32 mono or frame-major 1/2 channel, 1920..480000 frames')
    if not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError('normalized finite PCM required')
    def scalar(v,lo,hi):
        if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi:
            raise ValueError('invalid level parameter')
        return float(v)
    cap=scalar(max_cut_db,0,24)
    if not isinstance(events,(list,tuple)) or len(events)>32:
        raise ValueError('0..32 explicit events')
    prev=0; plan=[]
    for e in events:
        if not isinstance(e,Event) or type(e.start) is not int or type(e.end) is not int or not prev<=e.start<e.end<=len(x) or not 1920<=e.end-e.start<=96000:
            raise ValueError('sorted nonoverlapping spans, 40ms..2s')
        target=scalar(e.target_dbfs,-80,-6)
        prev=e.end
        core=x[e.start+FADE:e.end-FADE].astype(np.float64)
        rms=float(np.sqrt(np.mean(core*core)))
        db=20*np.log10(rms) if rms>0 else None
        cut=0. if db is None else float(np.clip(db-target,0,cap))
        plan.append((e,db,cut))
    y=x.copy(); rows=[]
    edge=.5-.5*np.cos(np.linspace(0,np.pi,FADE))
    for e,db,cut in plan:
        if cut>0:
            # Only compute sample gains for active spans. Shared-channel gain.
            g=10**(-cut/20); ge=10**(-cut*edge/20)
            if x.ndim==2: ge=ge[:,None]
            a,b=e.start,e.end
            y[a:a+FADE]=x[a:a+FADE]*ge
            y[a+FADE:b-FADE]=x[a+FADE:b-FADE]*g
            y[b-FADE:b]=x[b-FADE:b]*ge[::-1]
        rows.append(dict(start=e.start,end=e.end,input_core_dbfs=db,cut_db=cut,target_dbfs=e.target_dbfs,capped=bool(db is not None and db-e.target_dbfs>cap)))
    return y,dict(state='RENDERED' if any(r['cut_db']>0 for r in rows) else 'IDENTITY',events=rows)
