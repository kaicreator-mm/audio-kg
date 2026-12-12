"""Explicit-anchor offline time stretch. Synthetic-only candidate; no authority."""
from dataclasses import dataclass
from pathlib import Path
import importlib.util
import sys
import numpy as np

# Reuse the exact sibling prototype, without duplicating DSP or modifying sys.path.
_spec = importlib.util.spec_from_file_location('_r44_pv_shared', Path(__file__).resolve().parents[1] / 'p02_p03' / 'algorithms.py')
_pv = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _pv
_spec.loader.exec_module(_pv)

@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    anchors: tuple


def render(x, stretch, anchors, half_width=480):
    """Map explicit input-frame centers to round(center*stretch); lock cores.

    Mono 48 kHz float32, 0.25–10 s. 1–4 sorted centers, fixed 240–960
    frame half-width. Independently stretch the gaps with existing PV; blend
    each gap edge against original edge samples for a 240-frame seam.
    Refuse unsupported geometry or output; never crop or normalize silently.
    """
    x = _pv._audio(x)
    stretch = _pv._scalar(stretch, .8, 1.25)
    if type(half_width) is not int or not 240 <= half_width <= 960:
        raise ValueError('half_width must be integer 240..960')
    if not isinstance(anchors, (tuple, list)) or not 1 <= len(anchors) <= 4 or any(type(a) is not int for a in anchors):
        raise ValueError('1..4 integer anchors required')
    if list(anchors) != sorted(set(anchors)) or any(a-half_width < 0 or a+half_width >= len(x) for a in anchors):
        raise ValueError('sorted unique interior anchors required')
    if any(b-a < 2*half_width+1 for a,b in zip(anchors, anchors[1:])):
        raise ValueError('overlapping source cores')
    mapped = tuple(round(a*stretch) for a in anchors)
    nout = round(len(x)*stretch)
    cores = [(a-half_width,a+half_width+1,b-half_width,b+half_width+1) for a,b in zip(anchors,mapped)]
    def abstain(reason): return Result(x.copy(),'ABSTAIN',reason,())
    if stretch == 1: return Result(x.copy(),'IDENTITY','NEUTRAL',tuple(anchors))
    gaps=[]; si=ti=0
    for a,b,c,d in cores:
        gaps.append((si,a,ti,c)); si=b;ti=d
    gaps.append((si,len(x),ti,nout))
    for a,b,c,d in gaps:
        if b-a<12000 or d-c<1 or not .8 <= (d-c)/(b-a) <= 1.25:
            return abstain('GAP_SUPPORT')
    out=np.empty(nout,np.float32)
    fade=240; w=(.5-.5*np.cos(np.linspace(0,np.pi,fade))).astype(np.float32)
    for i,(a,b,c,d) in enumerate(gaps):
        r=_pv.phase_vocoder(x[a:b],(d-c)/(b-a))
        if r.status=='ABSTAIN' or len(r.audio)!=d-c: return abstain('GAP_RENDER')
        y=r.audio.copy()
        if i: y[:fade]=x[a:a+fade]*(1-w)+y[:fade]*w
        if i<len(cores): y[-fade:]=y[-fade:]*(1-w)+x[b-fade:b]*w
        out[c:d]=y
    for a,b,c,d in cores: out[c:d]=x[a:b]
    if not np.isfinite(out).all() or np.max(np.abs(out))>1: return abstain('OUTPUT_RANGE')
    return Result(out,'RENDERED','OK',mapped)
