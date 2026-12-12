"""Bounded independent CPU candidates. Synthetic research, no execution admission."""
from dataclasses import dataclass
import numpy as np
from scipy import signal, fft
SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    detail: dict

def _audio(x):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1: raise ValueError('normalized finite mono float32 48k .25–10s')
    return x

def _num(v,a,b):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not a<=v<=b: raise ValueError('parameter out of range')
    return float(v)

def _copy(x,status,reason,**d):return Result(x.copy(),status,reason,d)
def _finish(x,y,**d):
    if not np.isfinite(y).all() or np.max(np.abs(y))>1: return _copy(x,'ABSTAIN','OUTPUT_RANGE',**d)
    return Result(y.astype(np.float32),'RENDERED','OK',d)

def note_runs(x, hz, confidence, hop=480, min_frames=5, tolerance_cents=40.):
    """Read-only pitch-track segmentation. Equal-tempered MIDI proposals, not score truth.
    Low confidence, off-semitone pitch and short runs remain unassigned. No bridging gaps."""
    x=_audio(x); tolerance_cents=_num(tolerance_cents,25,50)
    if type(hop) is not int or not 120<=hop<=960 or type(min_frames) is not int or not 2<=min_frames<=20: raise ValueError('frame bounds')
    hz=np.asarray(hz); confidence=np.asarray(confidence)
    if hz.dtype.kind not in 'fiu' or confidence.dtype.kind not in 'fiu' or hz.shape!=confidence.shape or hz.shape!=(len(x)//hop,) or not np.isfinite(hz).all() or not np.isfinite(confidence).all() or np.any((hz<0)|(hz>2000)) or np.any((confidence<0)|(confidence>1)): raise ValueError('observation geometry')
    midi=69+12*np.log2(np.maximum(hz,1e-12)/440); nearest=np.rint(midi).astype(int)
    eligible=(hz>=70)&(confidence>=.8)&(np.abs(midi-nearest)*100<=tolerance_cents)
    labels=np.where(eligible,nearest,-1); bounds=np.r_[0,np.flatnonzero(labels[1:]!=labels[:-1])+1,len(labels)]
    spans=[{'start':int(a*hop),'end':int(b*hop),'midi':int(labels[a]),'mean_confidence':float(confidence[a:b].mean())} for a,b in zip(bounds[:-1],bounds[1:]) if labels[a]>=0 and b-a>=min_frames]
    return _copy(x,'OBSERVED','NOTE_RUNS',spans=spans,unassigned_frames=int(len(x)-sum(s['end']-s['start'] for s in spans)))

def reference_band_match(x, reference, max_db=6., strength=1.):
    """Relative broadband log-frequency shape matching; no individual formant claim."""
    x=_audio(x); reference=_audio(reference); max_db=_num(max_db,0,9); strength=_num(strength,0,1)
    if max_db==0 or strength==0:return _copy(x,'IDENTITY','NEUTRAL')
    bands=np.array([125,250,500,1000,2000,4000,8000],float)
    f,p=signal.welch(x.astype(float),SR,nperseg=4096,noverlap=2048,detrend=False)
    _,q=signal.welch(reference.astype(float),SR,nperseg=4096,noverlap=2048,detrend=False)
    def levels(z):return np.array([z[(f>=b/np.sqrt(2))&(f<b*np.sqrt(2))].sum() for b in bands])
    a,b=levels(p),levels(q)
    if min(a.max(),b.max())<1e-12 or np.any(a<a.max()*1e-5) or np.any(b<b.max()*1e-5):return _copy(x,'ABSTAIN','SPARSE_BAND_SUPPORT')
    d=10*np.log10(b/a); d-=d.mean(); d=np.clip(d*strength,-max_db,max_db)
    if np.max(np.abs(d))<1e-6:return _copy(x,'IDENTITY','SHAPE_MATCH')
    # Linear-phase magnitude interpolation, fade to neutral outside the measured bands.
    anchors=np.r_[0,62.5,bands,16000,24000]; gains=np.r_[0,0,d,0,0]
    xp=np.pad(x.astype(float),4096,mode='reflect'); hz=fft.rfftfreq(len(xp),1/SR)
    y=fft.irfft(fft.rfft(xp)*10**(np.interp(hz,anchors,gains)/20),len(xp))[4096:4096+len(x)]
    w=.5-.5*np.cos(np.linspace(0,np.pi,480)); y[:480]=x[:480]*(1-w)+y[:480]*w; y[-480:]=x[-480:]*(1-w[::-1])+y[-480:]*w[::-1]
    return _finish(x,y,band_db=d.tolist())

def varispeed_map(x, anchors):
    """Explicit output->input sample mapping, NOT pitch preserving. Linear interpolation.
    Same duration; endpoints fixed; slopes .8–1.25. Conservative lowpass when speeding up."""
    x=_audio(x)
    if not isinstance(anchors,(tuple,list)) or not 2<=len(anchors)<=32 or any(not isinstance(a,(list,tuple)) or len(a)!=2 or any(type(v) is not int for v in a) for a in anchors):raise ValueError('anchors')
    a=np.asarray(anchors,dtype=np.int64); n=len(x)
    if tuple(a[0])!=(0,0) or tuple(a[-1])!=(n-1,n-1) or np.any(a<0) or np.any(a>=n) or np.any(np.diff(a,axis=0)<=0):raise ValueError('monotonic endpoints')
    slopes=np.diff(a[:,1])/np.diff(a[:,0]);
    if np.any((slopes<.8)|(slopes>1.25)):return _copy(x,'ABSTAIN','UNSUPPORTED_SLOPE')
    if np.array_equal(a[:,0],a[:,1]):return _copy(x,'IDENTITY','NEUTRAL')
    z=x.astype(float); max_slope=float(slopes.max()); h=signal.firwin(129,.9/max_slope,window=('kaiser',8.0)); z=signal.convolve(np.pad(z,64,mode='reflect'),h,mode='valid',method='direct')
    coords=np.interp(np.arange(n),a[:,0],a[:,1]); y=np.interp(coords,np.arange(n),z)
    return _finish(x,y,anchors=a.tolist(),slopes=slopes.tolist())

def transient_shape(x, amount_db=-6., fast_ms=2., slow_ms=40.):
    """Causal fast/slow RMS contrast gain. Acoustic envelope, not onset identity.
    Attenuation or boost; no lookahead, no limiter; new transients may be missed."""
    x=_audio(x); amount_db=_num(amount_db,-12,12); fast_ms=_num(fast_ms,1,5); slow_ms=_num(slow_ms,20,100)
    if amount_db==0:return _copy(x,'IDENTITY','NEUTRAL')
    p=x.astype(float)**2
    def env(ms):
        alpha=np.exp(-1/(SR*ms/1000));return signal.lfilter([1-alpha],[1,-alpha],p)
    fast,slow=env(fast_ms),env(slow_ms)
    contrast=np.clip(10*np.log10((fast+1e-10)/(slow+1e-10))/12,0,1)
    gain=10**(amount_db*contrast/20);return _finish(x,x.astype(float)*gain,min_gain=float(gain.min()),max_gain=float(gain.max()))

def _noise_profile(z):
    # Same centered interior frames as scipy STFT [2:-2], bounded 64-frame blocks.
    n=1024; hop=256; padded=np.pad(z.astype(float),(512,512+(-len(z))%hop))
    frames=np.lib.stride_tricks.sliding_window_view(padded,n)[::hop][2:-2]
    w=signal.windows.hann(n,sym=False); total=np.zeros(513)
    for i in range(0,len(frames),64):
        a=fft.rfft(frames[i:i+64]*w,axis=1)/w.sum()
        total+=np.sum(np.abs(a)**2,axis=0)
    return total/len(frames)

def spectral_subtract(x, noise, oversubtraction=1.5, floor_db=-24.):
    """Explicit same-source stationary noise reference; power spectral subtraction.
    STFT 1024/256 Hann, floor prevents hard spectral holes. No automatic noise inference."""
    x=_audio(x); noise=_audio(noise); oversubtraction=_num(oversubtraction,0,3); floor_db=_num(floor_db,-36,-6)
    if oversubtraction==0 or not np.any(noise):return _copy(x,'IDENTITY','NEUTRAL')
    kw=dict(fs=SR,nperseg=1024,noverlap=768,window='hann',boundary='zeros',padded=True)
    _,_,a=signal.stft(x.astype(float),**kw)
    power=np.abs(a)**2; profile=_noise_profile(noise)[:,None]
    gain=np.sqrt(np.maximum(1-oversubtraction*profile/np.maximum(power,1e-30),10**(floor_db/10)))
    _,y=signal.istft(a*gain,fs=SR,nperseg=1024,noverlap=768,window='hann',boundary=True)
    return _finish(x,y[:len(x)],mean_gain=float(gain.mean()))
