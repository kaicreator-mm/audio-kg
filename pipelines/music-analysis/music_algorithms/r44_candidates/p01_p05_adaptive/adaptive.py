"""Bounded offline DSP candidates; synthetic replay only, no active registry."""
from dataclasses import dataclass
from fractions import Fraction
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
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or not (x.ndim==2 and x.shape[1]==2 if stereo else x.ndim==1) or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1: raise ValueError('finite normalized float32 48k .25–10s; expected channels')
    return x

def _num(x,lo,hi):
    if isinstance(x,(bool,np.bool_)) or not isinstance(x,(int,float,np.integer,np.floating)) or not np.isfinite(x) or not lo<=x<=hi:raise ValueError('parameter bounds')
    return float(x)

def _copy(x,status,reason,**detail):return Result(x.copy(),status,reason,detail)
def _finish(x,y,**detail):
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:return _copy(x,'ABSTAIN','OUTPUT_RANGE',**detail)
    return Result(y.astype(np.float32),'RENDERED','OK',detail)

def vibrato_observe(x, f0_hz, confidence, hop_frames=480):
    """Read-only sinusoidal regression of caller F0 track in cents, with linear trend.
    No automatic expression edit, no inference of F0 from waveform."""
    x=_audio(x); f=np.asarray(f0_hz); c=np.asarray(confidence)
    if type(hop_frames) is not int or not 240<=hop_frames<=960 or f.shape!=((len(x)+hop_frames-1)//hop_frames,) or c.shape!=f.shape or not np.isfinite(f).all() or not np.isfinite(c).all() or np.any((c<0)|(c>1)) or np.any((f<0)|(f>1000)):raise ValueError('track geometry')
    good=(c>=.8)&(f>=60); t=np.arange(len(f))*hop_frames/SR
    if len(x)<SR or good.mean()<.95:return _copy(x,'ABSTAIN','INSUFFICIENT_TRACK')
    t=t[good]; y=1200*np.log2(f[good]); t=t-t.mean(); trend=np.column_stack((np.ones(len(t)),t)); residual=y-trend@np.linalg.lstsq(trend,y,rcond=None)[0]
    if np.std(residual)<2:return _copy(x,'ABSTAIN','LOW_MODULATION')
    best=None
    for rate in np.arange(3.,8.0001,.05):
        a=np.column_stack((trend,np.sin(2*np.pi*rate*t),np.cos(2*np.pi*rate*t))); b=np.linalg.lstsq(a,y,rcond=None)[0]; mse=float(np.mean((y-a@b)**2))
        if best is None or mse<best[0]:best=(mse,rate,float(np.hypot(*b[2:])))
    mse,rate,depth=best; explained=1-mse/float(np.mean(residual**2))
    if explained<.8 or not 3<=depth<=100:return _copy(x,'ABSTAIN','NON_PERIODIC_OR_DEPTH',explained=explained)
    return _copy(x,'OBSERVED','PERIODIC_TRACK',rate_hz=float(rate),depth_cents=depth,explained=explained)

def clock_drift_resample(x, ppm):
    """Explicit source-clock correction using bounded rational polyphase resampling.
    Positive ppm denotes source clock faster than nominal, so output is shorter."""
    x=_audio(x);ppm=_num(ppm,-5000,5000)
    ratio=Fraction(1/(1+ppm*1e-6)).limit_denominator(4096)
    if ppm==0:return _copy(x,'IDENTITY','ZERO_DRIFT',up=1,down=1)
    if ratio==1 or abs(float(ratio)-1/(1+ppm*1e-6))*len(x)>.5:return _copy(x,'ABSTAIN','RATIO_RESOLUTION')
    y=signal.resample_poly(x.astype(float),ratio.numerator,ratio.denominator)
    target=round(len(x)/(1+ppm*1e-6)); y=y[:target]
    if len(y)!=target:return _copy(x,'ABSTAIN','OUTPUT_GEOMETRY')
    return _finish(x,y,up=ratio.numerator,down=ratio.denominator,output_frames=target)

def bass_stereo_width(x, width=0., crossover_hz=180.):
    """Complementary low-band side adjustment; mid is preserved, centered FIR."""
    x=_audio(x,True);width=_num(width,0,1.5);crossover_hz=_num(crossover_hz,100,400)
    if width==1:return _copy(x,'IDENTITY','UNITY')
    m=(x[:,0].astype(float)+x[:,1])/2;s=(x[:,0].astype(float)-x[:,1])/2
    h=signal.firwin(2049,crossover_hz,fs=SR,window=('kaiser',8.)); low=signal.fftconvolve(s,h,mode='same'); out=s+(width-1)*low
    return _finish(x,np.column_stack((m+out,m-out)),taps=len(h),centered=True)

def _gate_states(level,open_level,close_level,hold_frames):
    """Hysteresis with an explicit hold; boolean state is detector-rate, not sample-rate."""
    active=False; count=0; states=np.zeros(len(level),bool)
    for i,v in enumerate(level):
        if v>=open_level:active=True;count=hold_frames
        elif active:
            if v>=close_level:count=hold_frames
            elif count>0:count-=1
            else:active=False
        states[i]=active
    return states

def _block_rms(x,block):
    n=len(x); padded=np.pad(x.astype(float),(0,(-n)%block)); arr=padded.reshape(-1,block); sizes=np.full(len(arr),block);sizes[-1]=n-(len(arr)-1)*block
    return np.sqrt(np.sum(arr*arr,axis=1)/sizes)

def _block_rms_reference(x,block):
    return np.array([np.sqrt(np.mean(x[i:i+block].astype(float)**2)) for i in range(0,len(x),block)])

def hysteresis_gate(x, open_db=-24., close_db=-36., hold_ms=50., cut_db=18.):
    """Block RMS hysteresis with hold and causal sample gain smoothing."""
    x=_audio(x);open_db=_num(open_db,-60,-6);close_db=_num(close_db,-80,-6);hold_ms=_num(hold_ms,0,200);cut_db=_num(cut_db,0,36)
    if close_db>=open_db:raise ValueError('threshold ordering')
    block=240; n=len(x); rms=_block_rms(x,block)
    states=_gate_states(rms,10**(open_db/20),10**(close_db/20),round(hold_ms/5)); g=np.repeat(np.where(states,1.,10**(-cut_db/20)),block)[:n]
    # This is block-lookahead, not strict causality; filter gain itself has causal recurrence.
    a=np.exp(-1/(.005*SR)); smooth=signal.lfilter([1-a],[1,-a],g,zi=[a*g[0]])[0]
    return _finish(x,x*smooth,open_blocks=int(states.sum()),total_blocks=len(states))

def _haar_details(a,levels):
    ds=[]
    for _ in range(levels):
        ds.append((a[::2]-a[1::2])/np.sqrt(2));a=(a[::2]+a[1::2])/np.sqrt(2)
    return a,ds

def wavelet_shrink(x, noise, strength=1., levels=4):
    """Decimated orthonormal Haar soft threshold, explicit noise reference.
    Threshold separately by scale; no claim of shift invariance or speech separation."""
    x=_audio(x);noise=_audio(noise);strength=_num(strength,0,3)
    if type(levels) is not int or not 1<=levels<=6:raise ValueError('levels')
    if strength==0:return _copy(x,'IDENTITY','ZERO_STRENGTH')
    k=2**levels;a,ds=_haar_details(np.pad(x.astype(float),(0,(-len(x))%k),mode='reflect'),levels);_,ns=_haar_details(np.pad(noise.astype(float),(0,(-len(noise))%k),mode='reflect'),levels)
    ts=[float(strength*np.median(np.abs(d-np.median(d)))/.67448975) for d in ns]
    for d,t in zip(reversed(ds),reversed(ts)):
        d=np.sign(d)*np.maximum(np.abs(d)-t,0);z=np.empty(2*len(a));z[::2]=(a+d)/np.sqrt(2);z[1::2]=(a-d)/np.sqrt(2);a=z
    return _finish(x,a[:len(x)],thresholds=ts)
