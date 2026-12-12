"""Five independent, bounded offline P05 alternatives; no ACU/diagnostic authority."""
from dataclasses import dataclass
import numpy as np
from scipy import signal, fft, ndimage
SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str

def _audio(x):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError('finite normalized mono float32, 48k, 0.25–10s')
    return x

def _scalar(v,lo,hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi: raise ValueError('parameter')
    return float(v)

def _copy(x,reason='NEUTRAL',status='IDENTITY'): return Result(x.copy(),status,reason)
def _finish(x,y):
    if not np.isfinite(y).all() or np.max(np.abs(y))>1: return _copy(x,'OUTPUT_RANGE','ABSTAIN')
    return Result(y.astype(np.float32),'RENDERED','OK')

def _runs(mask):
    d=np.diff(np.r_[False,mask,False].astype(np.int8)); return list(zip(np.flatnonzero(d==1).tolist(),np.flatnonzero(d==-1).tolist()))

def click_innovations(x, threshold=.06, factor=8.):
    """Read-only local curvature evidence, not a click classifier. Isolated
    maxima only, with robust local median of absolute curvature as scale."""
    x=_audio(x); threshold=_scalar(threshold,.02,.5); factor=_scalar(factor,4,20)
    a=x.astype(float); r=np.abs(a[1:-1]-.5*(a[:-2]+a[2:]))
    med=ndimage.median_filter(r,size=31,mode='nearest')
    hits=np.flatnonzero((r[1:-1]>r[:-2])&(r[1:-1]>r[2:])&(r[1:-1]>=threshold)&(r[1:-1]>=factor*np.maximum(med[1:-1],1e-5)))+2
    return hits[(hits>=16)&(hits<len(x)-16)]

def noise_profile_gate(x, noise_start, noise_end, margin_db=6., floor_db=-18.):
    """Calibrate median STFT magnitude power from an explicit noise-only span
    in the same source. Ratio gate with smooth transition, no Wiener law."""
    x=_audio(x); margin_db=_scalar(margin_db,3,15); floor_db=_scalar(floor_db,-30,0)
    if type(noise_start) is not int or type(noise_end) is not int or not 0<=noise_start<noise_end<=len(x) or noise_end-noise_start<4096: raise ValueError('noise support')
    if floor_db==0: return _copy(x)
    n=1024; h=256
    _,_,z=signal.stft(x.astype(float),nperseg=n,noverlap=n-h,fs=SR)
    centers=np.arange(z.shape[1])*h
    mask=(centers>=noise_start+n//2)&(centers<=noise_end-n//2)
    if mask.sum()<8: return _copy(x,'NOISE_SUPPORT','ABSTAIN')
    p=np.median(np.abs(z[:,mask])**2,axis=1,keepdims=True)
    if p.max()<1e-16: return _copy(x,'NO_NOISE_ENERGY')
    r=10*np.log10(np.maximum(np.abs(z)**2,1e-20)/np.maximum(p,1e-20))
    w=np.clip((r-(margin_db-3))/6,0,1); w=w*w*(3-2*w)
    gain=10**(floor_db*(1-w)/20)
    _,y=signal.istft(z*gain,nperseg=n,noverlap=n-h,fs=SR)
    return _finish(x,y[:len(x)])

def local_quadratic_declip(x, ceiling=.8):
    """Fit a quadratic to four intact samples on each side of each known
    flat-top run; preserve sign and clipping inequality. Atomic refusal."""
    x=_audio(x); ceiling=_scalar(ceiling,.2,.95)
    if np.max(np.abs(x))>ceiling+2e-6: return _copy(x,'CEILING_MISMATCH','ABSTAIN')
    mask=np.abs(x)>=ceiling-2e-6; runs=_runs(mask)
    if not runs: return _copy(x,'NO_MASK')
    if mask.mean()>.2 or len(runs)>4096: return _copy(x,'MASK_SUPPORT','ABSTAIN')
    y=x.copy(); cached={}
    for a,b in runs:
        m=b-a
        if m>32 or a<4 or b+4>len(x) or mask[a-4:a].any() or mask[b:b+4].any() or np.any(np.sign(x[a:b])!=np.sign(x[a])): return _copy(x,'MASK_SUPPORT','ABSTAIN')
        # Cache only the geometry-dependent fit/prediction operator, not audio.
        if m not in cached:
            t=np.r_[np.arange(-4,0),np.arange(m,m+4)]/max(m,4)
            u=np.arange(m)/max(m,4)
            cached[m]=np.column_stack((np.ones(m),u,u*u))@np.linalg.pinv(np.column_stack((np.ones(8),t,t*t)))
        s=float(np.sign(x[a])); pred=cached[m]@np.r_[x[a-4:a],x[b:b+4]].astype(float)
        if np.any(s*pred<ceiling-.015): return _copy(x,'INCONSISTENT_CONTEXT','ABSTAIN')
        pred=s*np.maximum(s*pred,ceiling)
        if not np.isfinite(pred).all() or np.max(np.abs(pred))>1: return _copy(x,'OUTPUT_RANGE','ABSTAIN')
        y[a:b]=pred.astype(np.float32)
    return Result(y,'RENDERED','OK')

def hermite_declick(x, spans):
    """Explicit 1–32-sample gaps; cubic Hermite using adjacent endpoint slopes.
    Local interpolation, not AR extrapolation; wrong spans may damage audio."""
    x=_audio(x)
    if not isinstance(spans,(list,tuple)) or len(spans)>32: raise ValueError('spans')
    prev=0
    for a,b in spans:
        if type(a) is not int or type(b) is not int or a-prev<4 or b+4>len(x) or not 1<=b-a<=32: raise ValueError('span support')
        prev=b
    if not spans: return _copy(x,'NO_SPANS')
    y=x.copy()
    for a,b in spans:
        left=x[a-4:a].astype(float); right=x[b:b+4].astype(float)
        d=b-a+1; t=np.arange(1,d)/d
        l=left[-1]; r=right[0]; s0=np.median(np.diff(left)); s1=np.median(np.diff(right))
        z=(2*t**3-3*t*t+1)*l+(t**3-2*t*t+t)*d*s0+(-2*t**3+3*t*t)*r+(t**3-t*t)*d*s1
        if not np.isfinite(z).all() or np.max(np.abs(z))>1: return _copy(x,'OUTPUT_RANGE','ABSTAIN')
        y[a:b]=z.astype(np.float32)
    return Result(y,'RENDERED','OK')

def ar_spectral_inpaint(x, start_bin,end_bin,start_frame,end_frame):
    """Local 1024/256 STFT rectangle with two-sided complex AR(1) prediction.
    Estimate recurrence on four clean adjacent frames each side, blend
    predictions; refuse incoherent adjacent dynamics. Exact outside union."""
    x=_audio(x); n=1024; h=256; nf=(len(x)+h-1)//h+1
    if not all(type(v) is int for v in (start_bin,end_bin,start_frame,end_frame)) or not 1<=start_bin<end_bin<=512 or end_bin-start_bin>16 or not 4<=start_frame<end_frame<=nf-4 or end_frame-start_frame>16: raise ValueError('rectangle support')
    win=signal.windows.hann(n,sym=False); lo=(start_frame-4)*h-n//2; hi=(end_frame+3)*h+n//2
    xp=np.pad(x[max(lo,0):min(hi,len(x))].astype(float),(max(-lo,0),max(hi-len(x),0)))
    z=fft.rfft(np.lib.stride_tricks.sliding_window_view(xp,n)[::h]*win,axis=1)
    k=end_frame-start_frame; bins=slice(start_bin,end_bin); left=z[:4,bins]; right=z[-4:,bins][::-1]
    def predict(a):
        energy=np.sum(np.abs(a[:-1])**2,axis=0); coeff=np.sum(a[1:]*a[:-1].conj(),axis=0)/np.maximum(energy,1e-20)
        err=np.sum(np.abs(a[1:]-a[:-1]*coeff)**2)/max(np.sum(np.abs(a[1:])**2),1e-20)
        if np.sum(energy)<1e-12 or err>.2: return None
        coeff=np.divide(coeff,np.maximum(np.abs(coeff),1.0)) # no exponential growth
        return a[-1][None,:]*coeff[None,:]**np.arange(1,k+1)[:,None]
    f=predict(left); b=predict(right)
    if f is None or b is None: return _copy(x,'INCOHERENT_BOUNDARY','ABSTAIN')
    w=np.arange(1,k+1)[:,None]/(k+1); delta=np.zeros_like(z[4:4+k]); delta[:,bins]=(1-w)*f+w*b[::-1]-z[4:4+k,bins]
    patches=fft.irfft(delta,n=n,axis=1)*win; length=(k-1)*h+n; correction=np.zeros(length); norm=np.zeros(length)
    for i,p in enumerate(patches): correction[i*h:i*h+n]+=p
    start=start_frame*h-n//2; stop=start+length
    for j in range(max(0,start_frame-3),min(nf,end_frame+3)):
        a=j*h-n//2-start; u=max(a,0); v=min(a+n,length)
        if v>u: norm[u:v]+=win[u-a:v-a]**2
    u=max(0,start); v=min(len(x),stop); sl=slice(u-start,v-start)
    y=x.copy(); part=x[u:v].astype(float)+correction[sl]/norm[sl]
    if not np.isfinite(part).all() or np.max(np.abs(part))>1: return _copy(x,'OUTPUT_RANGE','ABSTAIN')
    y[u:v]=part.astype(np.float32); return Result(y,'RENDERED','OK')
