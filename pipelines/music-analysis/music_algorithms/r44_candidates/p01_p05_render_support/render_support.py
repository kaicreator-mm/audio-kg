"""Bounded source-free render support. No active ACU or actual-use authority."""
from dataclasses import dataclass
import numpy as np
from scipy import signal, ndimage

SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    detail: dict

def _audio(x, stereo=False):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or not (x.ndim==1 or (stereo and x.ndim==2 and x.shape[1]==2)) or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1: raise ValueError('finite normalized float32 48k .25–10s; expected channels')
    return x

def _num(v,lo,hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi: raise ValueError('parameter bounds')
    return float(v)

def _copy(x,status,reason,**detail): return Result(x.copy(),status,reason,detail)
def _finish(x,y,**detail):
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:return _copy(x,'ABSTAIN','OUTPUT_RANGE',**detail)
    return Result(y.astype(np.float32),'RENDERED','OK',detail)

def inverse_tremolo(x, rate_hz, depth, phase_rad=0., max_boost_db=6.):
    """Invert an explicit amplitude modulation law; not a tremolo detector."""
    x=_audio(x);rate_hz=_num(rate_hz,1,12);depth=_num(depth,0,.6);phase_rad=_num(phase_rad,-np.pi,np.pi);max_boost_db=_num(max_boost_db,0,9)
    if depth==0:return _copy(x,'IDENTITY','ZERO_DEPTH')
    gain=1/(1+depth*np.sin(2*np.pi*rate_hz*np.arange(len(x))/SR+phase_rad))
    gain=np.minimum(gain,10**(max_boost_db/20))
    return _finish(x,x*gain,max_gain=float(gain.max()),capped_frames=int(np.sum(gain>=10**(max_boost_db/20))))

def smoothed_reference_eq(x, reference, max_db=6., smooth_bins=12.):
    """Smoothed Welch log-spectrum ratio, centered 1025-tap FIR. Relative shape only."""
    x=_audio(x);reference=_audio(reference);max_db=_num(max_db,0,9);smooth_bins=_num(smooth_bins,4,32)
    if max_db==0:return _copy(x,'IDENTITY','ZERO_CAP')
    if min(np.sqrt(np.mean(x.astype(float)**2)),np.sqrt(np.mean(reference.astype(float)**2)))<.001:return _copy(x,'ABSTAIN','LOW_ENERGY')
    _,p=signal.welch(x.astype(float),SR,nperseg=2048,noverlap=1024);_,q=signal.welch(reference.astype(float),SR,nperseg=2048,noverlap=1024)
    # Floor relative to each spectrum, remove broadband level via median over 200–8000Hz.
    delta=10*np.log10(np.maximum(q,q.max()*1e-6)/np.maximum(p,p.max()*1e-6))
    delta=ndimage.gaussian_filter1d(delta,smooth_bins);delta-=np.median(delta[9:342]);delta=np.clip(delta,-max_db,max_db)
    h=signal.firwin2(1025,np.linspace(0,1,len(delta)),10**(delta/20))
    y=signal.fftconvolve(x.astype(float),h,mode='same')
    return _finish(x,y,filter_taps=1025,max_abs_requested_db=float(np.max(np.abs(delta))))

def correlation_crossfade(x, right, fade_frames=480):
    """Join explicit clips with energy normalization using overlap correlation.
    Refuse strongly opposed tails; abstention returns left only, never a valid join."""
    x=_audio(x);right=_audio(right)
    if type(fade_frames) is not int or not 48<=fade_frames<=2400 or len(x)+len(right)-fade_frames>480000:raise ValueError('join geometry')
    a=x[-fade_frames:].astype(float);b=right[:fade_frames].astype(float)
    norm=np.linalg.norm(a)*np.linalg.norm(b);rho=float(np.clip(np.dot(a,b)/norm,-1,1)) if norm>1e-12 else 0.
    if rho<-.5:return _copy(x,'ABSTAIN','ANTIPHASE',correlation=rho)
    w=np.linspace(0,1,fade_frames);u=np.cos(w*np.pi/2);v=np.sin(w*np.pi/2)
    # Bound normalization even for small negative rho. Exact endpoints.
    mixed=(u*a+v*b)/np.sqrt(1+2*max(0.,rho)*u*v);mixed[0]=a[0];mixed[-1]=b[-1]
    y=np.concatenate((x[:-fade_frames],mixed,right[fade_frames:]))
    return _finish(x,y,correlation=rho,overlap=[len(x)-fade_frames,len(x)],output_frames=len(y))

def _future_peak(p, ahead):
    return ndimage.maximum_filter1d(p,size=2*ahead+1,origin=-ahead,mode='constant',cval=0.)

def _future_peak_reference(p,ahead):
    return np.lib.stride_tricks.sliding_window_view(np.pad(p,(0,2*ahead)),2*ahead+1).max(axis=1)

def linked_lookahead_limit(x, ceiling_db=-3., lookahead_half_frames=120, release_ms=40.):
    """Offline forward-window linked sample-peak limiter, not true peak.
    Attack is immediate to the forward window's required gain; release is causal."""
    x=_audio(x,True);ceiling_db=_num(ceiling_db,-18,-.1);release_ms=_num(release_ms,5,300)
    if type(lookahead_half_frames) is not int or not 24<=lookahead_half_frames<=480:raise ValueError('lookahead')
    p=np.abs(x) if x.ndim==1 else np.max(np.abs(x),axis=1);ceiling=10**(ceiling_db/20)
    if p.max()<=ceiling:return _copy(x,'IDENTITY','BELOW_CEILING')
    target=np.minimum(1.,ceiling/np.maximum(_future_peak(p,lookahead_half_frames).astype(float),1e-12));coef=np.exp(-1/(SR*release_ms/1000));g=np.empty(len(x));prev=1.
    for i,t in enumerate(target):
        prev=min(t,1-(1-prev)*coef);g[i]=prev
    y=x*(g if x.ndim==1 else g[:,None]);return _finish(x,y,min_gain=float(g.min()),peak=float(np.max(np.abs(y))),lookahead_frames=2*lookahead_half_frames)

def calibrated_baseline(x, spans, max_abs_offset=.2, max_mad=.005):
    """Explicit baseline-only calibration spans, piecewise linear interpolation.
    Not an automatic detector; never estimate baseline from unknown voiced spans."""
    x=_audio(x);max_abs_offset=_num(max_abs_offset,.001,.3);max_mad=_num(max_mad,0,.03)
    if not isinstance(spans,(list,tuple)) or not 2<=len(spans)<=16:raise ValueError('calibration count')
    centers=[];offsets=[];prev=0
    # Validate every span before any signal-dependent refusal.
    for s in spans:
        if not isinstance(s,(list,tuple)) or len(s)!=2 or any(type(v) is not int for v in s):raise ValueError('span')
        a,b=s
        if not prev<=a<b<=len(x) or not 240<=b-a<=4800:raise ValueError('ordered calibration spans')
        prev=b
    for a,b in spans:
        z=x[a:b].astype(float);m=float(np.median(z));mad=float(np.median(np.abs(z-m)))
        if abs(m)>max_abs_offset or mad>max_mad:return _copy(x,'ABSTAIN','CALIBRATION_REJECTED',span=[a,b],mad=mad)
        centers.append((a+b-1)/2);offsets.append(m)
    baseline=np.interp(np.arange(len(x)),centers,offsets)
    return _finish(x,x-baseline,centers=centers,offsets=offsets)
