"""Bounded offline candidates, synthetic research only, not active ACUs."""
from dataclasses import dataclass
import numpy as np
from scipy import signal
SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    detail: dict

def _audio(x):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1: raise ValueError('mono normalized float32 48k .25–10s')
    return x

def _num(v,lo,hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi: raise ValueError('parameter bounds')
    return float(v)

def _copy(x,status,reason,**detail): return Result(x.copy(),status,reason,detail)
def _finish(x,y,**detail):
    if not np.isfinite(y).all() or np.max(np.abs(y))>1: return _copy(x,'ABSTAIN','OUTPUT_RANGE',**detail)
    return Result(y.astype(np.float32),'RENDERED','OK',detail)

def cepstral_reference_match(x, reference, lifter=24, cap_db=6.):
    """Low-quefrency log-power difference, centered FIR; not individual formant truth."""
    x=_audio(x); reference=_audio(reference); cap_db=_num(cap_db,0,9)
    if type(lifter) is not int or not 8<=lifter<=64: raise ValueError('lifter')
    if cap_db==0:return _copy(x,'IDENTITY','ZERO_CAP')
    def profile(a):
        _,p=signal.welch(a.astype(float),fs=SR,nperseg=2048,noverlap=1024,detrend=False)
        return p
    p,q=profile(x),profile(reference)
    if min(p.max(),q.max())<1e-12:return _copy(x,'ABSTAIN','LOW_ENERGY')
    # Refuse profiles with little broadband support; stationary harmonics need other routes.
    if min(np.mean(p>p.max()*1e-5),np.mean(q>q.max()*1e-5))<.4:return _copy(x,'ABSTAIN','SPARSE_PROFILE')
    d=10*np.log10(np.maximum(q,q.max()*1e-8)/np.maximum(p,p.max()*1e-8)); c=np.fft.irfft(d); w=np.zeros_like(c); taper=.5+.5*np.cos(np.pi*np.arange(lifter+1)/(lifter+1));w[:lifter+1]=taper;w[-lifter:]=taper[1:][::-1];w[0]=0
    gain=np.clip(np.fft.rfft(c*w).real,-cap_db,cap_db)
    h=signal.firwin2(1025,np.linspace(0,1,len(gain)),10**(gain/20),window='hann')
    return _finish(x,signal.fftconvolve(x.astype(float),h,mode='same'),gain_min_db=float(gain.min()),gain_max_db=float(gain.max()))

def phase_slope_align(x, reference, max_delay=64.):
    """Broadband, equal-clock reference alignment; FFT cross-phase slope after coarse lag.
    Returns cropped fixed geometry, not an edge-preserving edit."""
    x=_audio(x);reference=_audio(reference);max_delay=_num(max_delay,1,64)
    if x.shape!=reference.shape:raise ValueError('reference geometry')
    n=len(x); a=x.astype(float); b=reference.astype(float)
    if min(np.std(a),np.std(b))<1e-5:return _copy(x,'ABSTAIN','LOW_ENERGY')
    k=int(np.ceil(max_delay)); cc=signal.correlate(a,b,mode='full',method='fft')[n-1-k:n+k]; lag=int(np.argmax(cc))-k
    # Align integer lag on common support, then fit residual phase in the interior.
    if lag>=0:u=a[lag:];v=b[:n-lag]
    else:u=a[:n+lag];v=b[-lag:]
    if np.corrcoef(u,v)[0,1]<.85:return _copy(x,'ABSTAIN','UNRELATED_REFERENCE')
    win=signal.windows.hann(len(u),sym=False); A=np.fft.rfft(u*win); B=np.fft.rfft(v*win); f=np.fft.rfftfreq(len(u)); power=np.abs(A*B.conj()); good=(f>=.005)&(f<=.18)&(power>power.max()*1e-3)
    if good.sum()<32 or np.ptp(f[good])<.05:return _copy(x,'ABSTAIN','INSUFFICIENT_BANDWIDTH')
    z=np.angle(A[good]*B[good].conj()); omega=2*np.pi*f[good]; wt=power[good]; resid=-float(np.sum(wt*omega*z)/np.sum(wt*omega**2)); err=float(np.sqrt(np.average((z+omega*resid)**2,weights=wt)))
    delay=lag+resid
    if abs(resid)>.75 or abs(delay)>max_delay or err>.12:return _copy(x,'ABSTAIN','PHASE_INCONSISTENT',phase_error=err)
    if abs(delay)<1e-6:return _copy(x,'IDENTITY','ALIGNED',delay_frames=delay)
    # Centered sinc, shifted integer content via zero padding, explicit edge loss.
    integer=int(np.round(-delay)); frac=-delay-integer; q=np.arange(-64,65); h=np.sinc(q-frac)*np.kaiser(129,8.6); h/=h.sum(); z=signal.convolve(a,h,mode='same',method='direct'); y=np.zeros(n)
    if integer>=0:y[integer:]=z[:n-integer]
    else:y[:n+integer]=z[-integer:]
    return _finish(x,y,delay_frames=delay,phase_error=err,edge_guard=64+abs(integer))

def _rms(x,ms=20.):
    a=np.exp(-1/(SR*ms*.001)); return np.sqrt(np.maximum(signal.lfilter([1-a],[1,-a],x.astype(float)**2),1e-16))

def parallel_compress(x, threshold_db=-24., ratio=4., mix=.5):
    """Dry/wet aligned parallel feed-forward RMS compression, no makeup or limiter."""
    x=_audio(x); threshold_db=_num(threshold_db,-48,-6);ratio=_num(ratio,1,10);mix=_num(mix,0,1)
    if ratio==1 or mix==0:return _copy(x,'IDENTITY','NEUTRAL')
    level=20*np.log10(_rms(x)); gain=10**(-np.maximum(level-threshold_db,0)*(1-1/ratio)/20); y=x.astype(float)*(1-mix+mix*gain)
    return _finish(x,y,min_gain=float((1-mix+mix*gain).min()))

def upward_compress(x, threshold_db=-24., ratio=2., floor_db=-60., cap_db=9.):
    """Continuous low-level boost curve with a detector floor; noise can be boosted."""
    x=_audio(x);threshold_db=_num(threshold_db,-42,-12);ratio=_num(ratio,1,6);floor_db=_num(floor_db,-80,-48);cap_db=_num(cap_db,0,18)
    if ratio==1 or cap_db==0:return _copy(x,'IDENTITY','NEUTRAL')
    level=20*np.log10(_rms(x)); gain_db=np.minimum(cap_db,np.maximum(threshold_db-level,0)*(1-1/ratio))*np.clip((level-floor_db)/6,0,1)
    return _finish(x,x.astype(float)*10**(gain_db/20),max_gain_db=float(gain_db.max()))

def _fit_hum(frames, basis):
    # Fixed geometry matrix, one least-squares operator shared across local windows.
    return (frames @ np.linalg.pinv(basis).T) @ basis.T

def _fit_hum_reference(frames,basis):
    return np.stack([basis@np.linalg.lstsq(basis,row,rcond=None)[0] for row in frames])

def local_hum(x, base_hz=50., harmonics=2, cut_db=24.):
    """Overlap-add local known-frequency sinusoid projection for drifting amplitude.
    Does not infer hum, and may remove wanted same-frequency content."""
    x=_audio(x);base_hz=_num(base_hz,45,65);cut_db=_num(cut_db,0,36)
    if type(harmonics) is not int or not 1<=harmonics<=4:raise ValueError('harmonics')
    if cut_db==0:return _copy(x,'IDENTITY','ZERO_CUT')
    size=4800;hop=2400;n=len(x); padded=np.pad(x.astype(float),(hop,hop+(-n)%hop),mode='reflect'); frames=np.lib.stride_tricks.sliding_window_view(padded,size)[::hop]; t=np.arange(size)/SR; freq=2*np.pi*base_hz*t[:,None]*np.arange(1,harmonics+1);basis=np.concatenate((np.sin(freq),np.cos(freq)),axis=1)
    estimate=_fit_hum(frames,basis); win=signal.windows.hann(size,sym=False); out=np.zeros(len(padded));norm=np.zeros_like(out)
    for i,row in enumerate(estimate):
        j=i*hop;out[j:j+size]+=row*win;norm[j:j+size]+=win
    hum=out[hop:hop+n]/norm[hop:hop+n]; return _finish(x,x.astype(float)-(1-10**(-cut_db/20))*hum,frames=len(frames),window=size,hop=hop)
