"""Bounded source-free candidates. Event classifiers are proxies, not phonetic truth."""
from dataclasses import dataclass
import numpy as np
from scipy import signal, fft, ndimage

SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    spans: tuple=()

def audio(x):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 24000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError('mono normalized float32 48k; 0.5–10s')
    return x

def scalar(v,lo,hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi: raise ValueError('parameter out of bounds')
    return float(v)

def finish(x,y,spans=()):
    if not np.isfinite(y).all() or np.max(np.abs(y))>1: return Result(x.copy(),'ABSTAIN','OUTPUT_RANGE')
    y=y.astype(np.float32)
    return Result(y,'IDENTITY' if np.array_equal(x,y) else 'RENDERED','OK',tuple(spans))

def periodic_granular_pitch(x,f0_hz,cents):
    """Fixed-period synchronous grain overlap. Explicit F0 and stationary-period guard.
    No inferred epochs, no formant preservation or phonetic guarantee."""
    x=audio(x); f=scalar(f0_hz,80,400); c=scalar(cents,-300,300)
    if c==0: return Result(x.copy(),'IDENTITY','NEUTRAL')
    p=SR/f; lag=round(p); z=x.astype(float)
    # Require periodicity in every quarter, not just a global average.
    for a in np.array_split(z,4):
        if np.sqrt(np.mean(a*a))<1e-4 or np.dot(a[:-lag],a[lag:])/(np.linalg.norm(a[:-lag])*np.linalg.norm(a[lag:])+1e-30)<.93:
            return Result(x.copy(),'ABSTAIN','PERIODICITY')
    hop=p/2**(c/1200); half=int(np.ceil(p)); offsets=np.arange(-half,half+1); w=np.maximum(0,.5+.5*np.cos(np.pi*np.clip(offsets/p,-1,1)))
    pad=2*half; src=np.pad(z,pad,mode='reflect'); t=np.arange(len(src),dtype=float); y=np.zeros(len(x)+2*pad); den=np.zeros_like(y)
    for j in range(int(np.ceil((len(x)+half)/hop))+1):
        dst=round(j*hop); center=round(dst/p)*p
        vals=np.interp(center+pad+offsets,t,src)
        ids=dst+pad+offsets; keep=(ids>=0)&(ids<len(y)); ids=ids[keep]; ww=w[keep]
        y[ids]+=vals[keep]*ww; den[ids]+=ww
    if np.min(den[pad:pad+len(x)])<1e-8: return Result(x.copy(),'ABSTAIN','SUPPORT')
    y=y[pad:pad+len(x)]/den[pad:pad+len(x)]; fade=480; w=.5-.5*np.cos(np.linspace(0,np.pi,fade)); y[:fade]=z[:fade]*(1-w)+y[:fade]*w; y[-fade:]=z[-fade:]*w+y[-fade:]*(1-w)
    return finish(x,y)

N=1024; H=256

def features(x):
    z=np.pad(x.astype(float),(N//2,N//2)); w=signal.windows.hann(N,sym=False)
    frames=np.lib.stride_tricks.sliding_window_view(z,N)[::H]; f=fft.rfftfreq(N,1/SR); power=np.abs(fft.rfft(frames*w,axis=1))**2
    # one-sided weights for energy; flatness computed separately from unweighted bins
    power[:,1:-1]*=2
    total=power.sum(axis=1); rms=np.sqrt(total/(N*np.sum(w*w))); return f,power,total,rms

def event_spans(mask,n,min_ms,max_ms):
    # merge only consecutive positive frames; support includes half-window; merge overlapping support
    d=np.diff(np.r_[False,mask,False].astype(np.int8)); starts=np.flatnonzero(d==1); ends=np.flatnonzero(d==-1); spans=[]
    for a,b in zip(starts,ends):
        if (b-a)*H<min_ms*SR/1000 or (b-a)*H>max_ms*SR/1000: continue
        l=max(0,int(a*H-N//2)); r=min(n,int((b-1)*H+N//2))
        if spans and l<=spans[-1][1]: spans[-1]=(spans[-1][0],r)
        else: spans.append((l,r))
    return tuple(spans)

def _edit(x,spans,component,cut):
    z=x.astype(float); y=z.copy()
    for a,b in spans:
        edge=min(480,(b-a)//2); w=np.ones(b-a); q=.5-.5*np.cos(np.linspace(0,np.pi,edge)); w[:edge]=q; w[-edge:]=q[::-1]
        y[a:b]-=(1-10**(-cut/20))*w*component[a:b]
    return finish(x,y,spans)

def flatness(p):
    return np.exp(np.mean(np.log(np.maximum(p,1e-30)),axis=1))/np.maximum(np.mean(p,axis=1),1e-30)

def noise_deess(x,cut_db=9):
    """Broad high-band noise proxy + minimum duration; explicit bounded attenuation."""
    x=audio(x); cut=scalar(cut_db,0,18); f,p,total,rms=features(x); band=(f>=4500)&(f<=10000); high=p[:,band]; ratio=high.sum(axis=1)/np.maximum(total,1e-30)
    mask=(ratio>.35)&(flatness(high)>.35)&(rms>.005)
    spans=event_spans(mask,len(x),20,500)
    if not spans or cut==0:return Result(x.copy(),'IDENTITY','NO_ACTION',spans)
    comp=signal.fftconvolve(x.astype(float),signal.firwin(513,[4500,10000],fs=SR,pass_zero=False),mode='same')
    return _edit(x,spans,comp,cut)

def transient_low_cut(x,cut_db=12):
    """LF dominance relative to surrounding frame median; short-event-only heuristic."""
    x=audio(x); cut=scalar(cut_db,0,18); f,p,total,rms=features(x); band=(f>=0)&(f<=187.5); low=p[:,band].sum(axis=1); local=ndimage.median_filter(low,size=101,mode='nearest'); mask=(low/np.maximum(total,1e-30)>.65)&(low>8*np.maximum(local,1e-12))&(rms>.015)
    spans=event_spans(mask,len(x),15,350)
    if not spans or cut==0:return Result(x.copy(),'IDENTITY','NO_ACTION',spans)
    comp=signal.fftconvolve(x.astype(float),signal.firwin(1025,180,fs=SR),mode='same')
    return _edit(x,spans,comp,cut)

def noise_breath_control(x,cut_db=9):
    """Moderate-energy broadband noise proxy. No speech or breath identity inference."""
    x=audio(x); cut=scalar(cut_db,0,18); f,p,total,rms=features(x); band=(f>=500)&(f<=8000); mid=p[:,band]; share=mid.sum(axis=1)/np.maximum(total,1e-30); mask=(share>.5)&(flatness(mid)>.35)&(rms>.004)&(rms<.08)
    spans=event_spans(mask,len(x),50,600)
    return _edit(x,spans,x.astype(float),cut) if spans and cut else Result(x.copy(),'IDENTITY','NO_ACTION',spans)

def feedback_compress(x,threshold_db=-24,ratio=4,attack_ms=10,release_ms=80):
    """Feedback RMS compressor: previous output updates detector and gain.
    Output equilibrium ratio for stationary envelope; no limiter/lookahead guarantee."""
    x=audio(x); th=scalar(threshold_db,-60,0); r=scalar(ratio,1,8); a=scalar(attack_ms,2,100); rel=scalar(release_ms,20,500)
    if r==1:return Result(x.copy(),'IDENTITY','NEUTRAL')
    z=x.astype(float); y=np.empty_like(z); power=0.; g=0.; det=-np.expm1(-1/(.02*SR)); aa=-np.expm1(-1/(a*SR/1000)); rr=-np.expm1(-1/(rel*SR/1000))
    import math
    for i,s in enumerate(z):
        target=-(r-1)*max(0.,10*math.log10(max(power,1e-30))-th); target=max(-24.,target); g+=(aa if target<g else rr)*(target-g); v=s*10**(g/20); y[i]=v; power+=det*(v*v-power)
    return finish(x,y)
