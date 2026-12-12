"""Explicit-span context note inference + spectral renderer; offline prototype only."""
from dataclasses import dataclass
import numpy as np
from p02_p03_reused import _audio, _scalar
from pitch import pitch_shift

@dataclass(frozen=True)
class Span:
    start: int
    end: int
    f0_hz: float
    confidence: float

@dataclass(frozen=True)
class Correction:
    audio: np.ndarray
    status: str
    reason: str
    notes: tuple
    cents: tuple


def _check(spans, notes, n):
    if not isinstance(spans,(list,tuple)) or not 1<=len(spans)<=32: raise ValueError('1–32 spans')
    if not isinstance(notes,(list,tuple)) or not 1<=len(notes)<=49 or any(type(k) is not int or not 36<=k<=84 for k in notes) or list(notes)!=sorted(set(notes)):
        raise ValueError('sorted unique allowed MIDI notes 36–84')
    prev=0
    for s in spans:
        if not isinstance(s,Span) or type(s.start) is not int or type(s.end) is not int or not prev<=s.start<s.end<=n or s.end-s.start<12000: raise ValueError('ordered nonoverlapping spans >=12000 frames')
        _scalar(s.f0_hz,55,1200); _scalar(s.confidence,0,1); prev=s.end


def infer(spans, allowed_notes, *, frames, transition_penalty=.8, minimum_confidence=.8):
    """Viterbi on adjacent caller-defined observations, no audio/F0 detection.
    Cost = squared semitone distance weighted by confidence + fixed change cost.
    Gaps, low confidence and impossible <=100c observations break the chain.
    """
    if type(frames) is not int or not 12000<=frames<=480000: raise ValueError('frame bound')
    _check(spans,allowed_notes,frames)
    p=_scalar(transition_penalty,0,4); threshold=_scalar(minimum_confidence,.5,1)
    keys=np.asarray(allowed_notes,dtype=np.float64)
    midi=np.array([69+12*np.log2(s.f0_hz/440) for s in spans])
    dist=midi[:,None]-keys
    emission=np.where(np.abs(dist)<=1+1e-10,dist**2*np.array([s.confidence for s in spans])[:,None],np.inf)
    valid=[s.confidence>=threshold and np.isfinite(emission[i]).any() for i,s in enumerate(spans)]
    result=[None]*len(spans); i=0
    while i<len(spans):
        if not valid[i]: i+=1; continue
        j=i+1
        while j<len(spans) and valid[j] and spans[j].start==spans[j-1].end: j+=1
        # Deterministic ties: sorted ascending notes, first argmin.
        score=emission[i].copy(); back=[]
        trans=p*(keys[:,None]!=keys[None,:])
        for k in range(i+1,j):
            costs=score[:,None]+trans
            parent=np.argmin(costs,axis=0); back.append(parent)
            score=costs[parent,np.arange(len(keys))]+emission[k]
        q=int(np.argmin(score)); result[j-1]=int(keys[q])
        for k in range(j-2,i-1,-1): q=int(back[k-i][q]); result[k]=int(keys[q])
        i=j
    return tuple(result)


def render(x, spans, allowed_notes, *, transition_penalty=.8, minimum_confidence=.8, deadband_cents=5.):
    """Apply constant shift per declared span, 20ms fades. All-or-nothing on
    renderer failure; low-confidence/unreachable spans and gaps are untouched.
    Confidence and source observations are caller assertions, not truth.
    """
    x=_audio(x); dead=_scalar(deadband_cents,0,20)
    notes=infer(spans,allowed_notes,frames=len(x),transition_penalty=transition_penalty,minimum_confidence=minimum_confidence)
    corrections=tuple(None if k is None else float(100*(k-(69+12*np.log2(s.f0_hz/440)))) for s,k in zip(spans,notes))
    y=x.copy(); edited=False; w=.5-.5*np.cos(np.linspace(0,np.pi,960))
    for s,c in zip(spans,corrections):
        if c is None or abs(c)<=dead: continue
        source=x[s.start:s.end]
        if np.sqrt(np.mean(source.astype(np.float64)**2))<1e-4:
            return Correction(x.copy(),'ABSTAIN','LOW_ENERGY',notes,corrections)
        r=pitch_shift(source,c)
        if r.status!='RENDERED' or r.audio.shape!=source.shape:
            return Correction(x.copy(),'ABSTAIN','RENDERER_'+r.reason,notes,corrections)
        z=r.audio.copy(); z[:960]=source[:960]*(1-w)+z[:960]*w; z[-960:]=source[-960:]*w+z[-960:]*(1-w)
        if not np.isfinite(z).all() or np.max(np.abs(z))>1:
            return Correction(x.copy(),'ABSTAIN','OUTPUT_RANGE',notes,corrections)
        y[s.start:s.end]=z; edited=True
    return Correction(y,'RENDERED' if edited else 'IDENTITY','OK' if edited else 'NO_EDIT',notes,corrections)
