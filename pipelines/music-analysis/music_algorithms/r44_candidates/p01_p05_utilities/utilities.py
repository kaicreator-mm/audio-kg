"""Bounded source-free analysis and processing candidates; no ACU authority."""
from dataclasses import dataclass
import numpy as np
from scipy import fft, signal
SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    detail: dict

def audio(x, stereo=False):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=(2 if stereo else 1) or (stereo and x.shape[1]!=2) or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1: raise ValueError('finite normalized float32 48k, .25–10s; mono or explicit stereo')
    return x

def num(v,lo,hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi: raise ValueError('parameter range')
    return float(v)

def unchanged(x,status,reason,**detail): return Result(x.copy(),status,reason,detail)
def finish(x,y,**detail):
    if y.shape!=x.shape or not np.isfinite(y).all() or np.max(np.abs(y))>1: return unchanged(x,'ABSTAIN','OUTPUT_RANGE',**detail)
    return Result(y.astype(np.float32),'RENDERED','OK',detail)

def _nsdf(z,lo,hi):
    # Linear autocorrelation; prefix sums supply lag-dependent energy.
    n=len(z); size=fft.next_fast_len(2*n-1); f=fft.rfft(z,size); ac=fft.irfft(f*f.conj(),size)[:hi+2]
    cs=np.r_[0.,np.cumsum(z*z)]; k=np.arange(hi+2)
    score=2*ac/np.maximum(cs[n-k]+cs[n]-cs[k],1e-30)
    peaks=signal.find_peaks(score)[0]; peaks=peaks[(peaks>=lo)&(peaks<=hi)&(score[peaks]>=.8)]
    if not len(peaks): return None,0.
    j=int(peaks[score[peaks]>=.9*np.max(score[peaks])][0]); a,b,c=score[j-1:j+2]; d=a-2*b+c
    offset=np.clip(.5*(a-c)/d,-.5,.5) if d<0 else 0.
    return float(SR/(j+offset)),float(np.clip(b,0,1))

def pitch_track(x,min_hz=80.,max_hz=600.):
    """NSDF first-strong-period frame evidence, 2048/480, complete frames only.
    Returned F0 may be octave-ambiguous; no notes or edit authority."""
    x=audio(x); min_hz=num(min_hz,70,200); max_hz=num(max_hz,250,800)
    lo=int(np.ceil(SR/max_hz)); hi=int(np.floor(SR/min_hz)); rows=[]
    for start in range(0,len(x)-2048+1,480):
        z=x[start:start+2048].astype(float); z-=z.mean()
        hz,confidence=_nsdf(z,lo,hi) if np.sqrt(np.mean(z*z))>=1e-4 else (None,0.)
        rows.append(dict(frame=start+1024,hz=hz,periodicity=confidence))
    return unchanged(x,'OBSERVED','FRAME_PERIODICITY',frames=rows)

def _flux_frames(z):
    win=signal.windows.hann(1024,sym=False); frames=np.lib.stride_tricks.sliding_window_view(z,1024)[::256]
    # bounded batches instead of a full frame matrix
    prev=None; values=[]
    for k in range(0,len(frames),64):
        m=np.log1p(100*np.abs(fft.rfft(frames[k:k+64]*win,axis=1))/win.sum())
        before=np.vstack([m[0] if prev is None else prev,m[:-1]])
        values.extend(np.mean(np.maximum(m-before,0),axis=1));prev=m[-1]
    return np.array(values)

def onset_flux(x,sensitivity=5.):
    """Positive log spectral flux with global robust threshold, 1024/256.
    Acoustic onset proposals only; no transient anchors or edit authority."""
    x=audio(x); sensitivity=num(sensitivity,2,12); v=_flux_frames(x.astype(float)); med=np.median(v); mad=np.median(np.abs(v-med))
    threshold=max(.001,med+sensitivity*1.4826*mad)
    peaks=signal.find_peaks(v,height=threshold,distance=8)[0]
    return unchanged(x,'OBSERVED','SPECTRAL_FLUX',frames=(peaks*256+512).tolist(),scores=v[peaks].tolist(),threshold=float(threshold))

def downward_expand(x,threshold_db=-30.,ratio=2.,max_cut_db=18.,attack_ms=10.,release_ms=80.):
    """Causal RMS downward expander. Attenuates quiet wanted audio too.
    Attack opens gain; release closes it, no lookahead or hard gate."""
    x=audio(x); threshold_db=num(threshold_db,-60,-10); ratio=num(ratio,1,4); max_cut_db=num(max_cut_db,0,30); attack_ms=num(attack_ms,1,100); release_ms=num(release_ms,10,500)
    if ratio==1 or max_cut_db==0:return unchanged(x,'IDENTITY','NEUTRAL')
    z=x.astype(float); a=np.exp(-1/(.01*SR)); power=signal.lfilter([1-a],[1,-a],z*z)[0:] # causal zero initialization
    db=10*np.log10(np.maximum(power,1e-20)); target=np.clip((ratio-1)*(db-threshold_db),-max_cut_db,0.)
    opening=np.exp(-1000/(SR*attack_ms));closing=np.exp(-1000/(SR*release_ms));g=np.empty(len(z)); prev=0.
    for i,t in enumerate(target):
        k=opening if t>prev else closing; prev=k*prev+(1-k)*t;g[i]=prev
    return finish(x,z*np.power(10.,g/20),min_gain_db=float(g.min()))

def stereo_width(x,width=1.):
    """Explicit stereo mid/side width, no automatic level scaling.
    Mid remains invariant to float rounding; width=0 discards side."""
    x=audio(x,stereo=True);width=num(width,0,2)
    if width==1:return unchanged(x,'IDENTITY','NEUTRAL')
    a=x.astype(float);mid=(a[:,0]+a[:,1])*.5;side=(a[:,0]-a[:,1])*.5*width
    return finish(x,np.column_stack((mid+side,mid-side)),width=width)

def multisine_gap(x,span,frequencies):
    """Caller-owned short gap and explicit stationary sinusoid basis.
    Fit both context sides; reject mismatched context, no frequency inference.
    Unmasked samples are exact; no extrapolation guarantee across a hidden change."""
    x=audio(x); a,b=span
    if any(isinstance(i,(bool,np.bool_)) or not isinstance(i,(int,np.integer)) for i in (a,b)) or not 1<=b-a<=480 or a<2048 or b>len(x)-2048: raise ValueError('gap geometry')
    f=np.array([num(v,80,10000) for v in frequencies]);
    if not 1<=len(f)<=8 or len(np.unique(f))!=len(f):raise ValueError('frequency set')
    def design(k):
        p=2*np.pi*np.asarray(k)[:,None]*f[None,:]/SR; return np.column_stack([np.cos(p),np.sin(p)])
    k=np.r_[np.arange(-2048,0),np.arange(b-a,b-a+2048)]; m=design(k); z=np.r_[x[a-2048:a],x[b:b+2048]].astype(float)
    coef,_,rank,s=np.linalg.lstsq(m,z,rcond=None); err=np.linalg.norm(m@coef-z)/max(np.linalg.norm(z),1e-30)
    if rank!=m.shape[1] or s[0]/max(s[-1],1e-30)>100 or np.sqrt(np.mean(z*z))<1e-4 or err>.05:return unchanged(x,'ABSTAIN','CONTEXT_MISMATCH',relative_error=float(err))
    y=x.astype(float);y[a:b]=design(np.arange(b-a))@coef
    return finish(x,y,span=[int(a),int(b)],relative_error=float(err))
