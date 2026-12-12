"""Explicit transient cores with correlation-aligned waveform overlap-add gaps."""
from dataclasses import dataclass
import numpy as np
from scipy import signal

@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    anchors: tuple


def gap(x,nout):
    """960-sample grains, 480 synthesis hop, ±240 correlation search.
    Direct waveform crossfade, no spectral phase accumulator.
    """
    n=len(x); grain=960; hop=480; search=240
    if n<4800 or nout<4800 or not .8<=nout/n<=1.25:return None
    if n==nout:return x.copy()
    y=np.empty(nout+grain,np.float64); y[:grain]=x[:grain]; used=grain
    w=.5-.5*np.cos(np.linspace(0,np.pi,hop))
    for j in range(hop,nout,hop):
        nom=round(j*n/nout); lo=max(0,nom-search);hi=min(n-grain,nom+search)
        if lo>hi:lo=hi=n-grain
        ref=y[j:j+hop]; z=x[lo:hi+hop].astype(np.float64)
        c=signal.correlate(z,ref,mode='valid',method='direct'); cs=np.r_[0.,np.cumsum(z*z)]; norm=np.sqrt(np.maximum(cs[hop:]-cs[:-hop],0.)*np.dot(ref,ref))
        score=c/np.maximum(norm,1e-12)
        # Silence tie uses closest nominal start, not arbitrary left edge.
        score-=1e-8*np.abs(np.arange(lo,hi+1)-nom)
        a=lo+int(np.argmax(score)); seg=x[a:a+grain]
        y[j:j+hop]=ref*(1-w)+seg[:hop]*w; y[j+hop:j+grain]=seg[hop:]; used=j+grain
    return y[:nout].astype(np.float32)


def render(x,stretch,anchors,half_width=480):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:raise ValueError('normalized 48k mono float32')
    if isinstance(stretch,bool) or not isinstance(stretch,(float,int)) or not .8<=stretch<=1.25:raise ValueError('stretch .8–1.25')
    if type(half_width) is not int or not 240<=half_width<=960 or not isinstance(anchors,(list,tuple)) or not 1<=len(anchors)<=4 or any(type(a) is not int or not half_width<=a<len(x)-half_width for a in anchors) or list(anchors)!=sorted(set(anchors)) or any(b-a<2*half_width+1 for a,b in zip(anchors,anchors[1:])):raise ValueError('invalid anchors')
    mapped=tuple(round(a*stretch) for a in anchors); nout=round(len(x)*stretch)
    def abstain(reason):return Result(x.copy(),'ABSTAIN',reason,())
    if stretch==1:return Result(x.copy(),'IDENTITY','NEUTRAL',tuple(anchors))
    y=np.empty(nout,np.float32); si=ti=0; fade=240; w=.5-.5*np.cos(np.linspace(0,np.pi,fade))
    for a,b in zip((*anchors,len(x)+half_width),(*mapped,nout+half_width)):
        end=a-half_width; dest=b-half_width
        z=gap(x[si:end],dest-ti)
        if z is None:return abstain('GAP_SUPPORT')
        if si:z[:fade]=x[si:si+fade]*(1-w)+z[:fade]*w
        if end<len(x):z[-fade:]=z[-fade:]*(1-w)+x[end-fade:end]*w
        y[ti:dest]=z
        if end<len(x):
            y[dest:b+half_width+1]=x[end:a+half_width+1]; si=a+half_width+1;ti=b+half_width+1
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:return abstain('OUTPUT_RANGE')
    return Result(y,'RENDERED','OK',mapped)
