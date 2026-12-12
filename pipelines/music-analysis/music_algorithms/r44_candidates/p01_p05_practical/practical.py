"""Bounded source-free DSP prototypes, 48 kHz, no execution authority."""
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

def _audio(x,channels=1):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=(1 if channels==1 else 2) or (channels==2 and x.shape[1]!=2) or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1: raise ValueError('finite normalized float32 48k .25–10s, declared channels')
    return x

def _num(x,a,b):
    if isinstance(x,(bool,np.bool_)) or not isinstance(x,(int,float,np.integer,np.floating)) or not np.isfinite(x) or not a<=x<=b: raise ValueError('parameter bounds')
    return float(x)

def _int(x,a,b):
    if type(x) is not int or not a<=x<=b: raise ValueError('integer bounds')
    return x

def _copy(x,status,reason,**detail):return Result(x.copy(),status,reason,detail)
def _finish(x,y,**detail):
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:return _copy(x,'ABSTAIN','OUTPUT_RANGE',**detail)
    return Result(y.astype(np.float32),'RENDERED','OK',detail)

def amplitude_modulation_observe(x,rate_hz=5.):
    """Estimate known-rate sinusoidal AM depth of narrowband carrier; read-only."""
    x=_audio(x);f=_num(rate_hz,2,12)
    if len(x)<96000:return _copy(x,'ABSTAIN','SHORT_SUPPORT')
    z=signal.hilbert(x.astype(float));env=np.abs(z);n=len(x);s=slice(4800,n-4800);t=np.arange(n)[s]/SR
    # Reject broad instantaneous frequency / unresolved carrier rather than claiming arbitrary vibrato.
    inst=np.diff(np.unwrap(np.angle(z)))*SR/(2*np.pi);v=inst[4800:n-4801]
    if np.median(v)<80 or np.median(v)>2000 or np.std(v)>10 or np.min(env[s])<.005:return _copy(x,'ABSTAIN','UNSTABLE_CARRIER')
    B=np.column_stack((np.ones(len(t)),np.sin(2*np.pi*f*t),np.cos(2*np.pi*f*t)));c=np.linalg.lstsq(B,env[s],rcond=None)[0]
    depth=np.hypot(*c[1:])/c[0];res=np.sqrt(np.mean((B@c-env[s])**2))/c[0]
    if res>.05 or depth<.01:return _copy(x,'ABSTAIN','NO_SUPPORTED_AM',relative_residual=float(res))
    return _copy(x,'OBSERVED','EXPLICIT_RATE_AM',depth=float(depth),rate_hz=f,relative_residual=float(res))

def harmonic_residual_balance(x,f0_hz=200.,harmonics=5,residual_db=-6.):
    """Stationary harmonic subspace plus residual gain; not voice/noise separation."""
    x=_audio(x);f=_num(f0_hz,80,500);k=_int(harmonics,1,12);g=_num(residual_db,-12,6)
    if g==0:return _copy(x,'IDENTITY','ZERO_GAIN')
    def basis(t):
        a=2*np.pi*f/SR*t[:,None]*np.arange(1,k+1);return np.column_stack((np.cos(a),np.sin(a)))
    v=x.astype(float);b=basis(np.arange(12000));c=np.linalg.lstsq(b,v[:12000],rcond=None)[0];d=np.linalg.lstsq(basis(np.arange(len(x)-12000,len(x))),v[-12000:],rcond=None)[0]
    if np.linalg.norm(c)<.01 or np.linalg.norm(c-d)>.15*np.linalg.norm(c):return _copy(x,'ABSTAIN','UNSTABLE_HARMONICS')
    y=np.empty_like(v);gain=10**(g/20)
    for s in range(0,len(x),8192):
        e=min(len(x),s+8192);h=basis(np.arange(s,e))@c;y[s:e]=h+gain*(v[s:e]-h)
    return _finish(x,y,residual_gain=gain)

def energy_onsets(x,rise_db=9.,floor_db=-40.):
    """Positive block RMS novelty, reports candidate boundaries only."""
    x=_audio(x);rise=_num(rise_db,3,24);floor=_num(floor_db,-70,-15);block=240;n=len(x)//block
    db=20*np.log10(np.maximum(np.sqrt(np.mean(x[:n*block].astype(float).reshape(n,block)**2,axis=1)),1e-8));delta=np.diff(db)
    hits=np.flatnonzero((delta>=rise)&(db[1:]>=floor))+1
    return _copy(x,'OBSERVED','BLOCK_ENERGY_RISE',frames=(hits*block).tolist(),block=block)

def tempo_periodicity(x,novelty,low_bpm=60.,high_bpm=180.):
    """Autocorrelation of caller-provided 100 Hz nonnegative novelty; no beat-phase inference."""
    x=_audio(x);lo=_num(low_bpm,40,100);hi=_num(high_bpm,120,240);a=np.asarray(novelty,dtype=float)
    if a.ndim!=1 or len(a)!=len(x)//480 or len(a)<400 or not np.isfinite(a).all() or np.min(a)<0:raise ValueError('novelty geometry')
    v=a-a.mean();power=np.dot(v,v)
    if power<1e-8:return _copy(x,'ABSTAIN','FLAT_NOVELTY')
    lags=np.arange(int(np.ceil(6000/hi)),int(np.floor(6000/lo))+1);scores=np.array([np.dot(v[k:],v[:-k])/power for k in lags]);i=np.argmax(scores)
    if scores[i]<.35:return _copy(x,'ABSTAIN','WEAK_PERIOD')
    return _copy(x,'OBSERVED','PERIOD_HYPOTHESIS',bpm=float(6000/lags[i]),score=float(scores[i]))

def _block_rms_scalar(v,block):
    return np.array([np.sqrt(np.mean(v[i:i+block]**2)) for i in range(0,len(v),block)])

def _block_rms(v,block):
    n=len(v)//block; a=np.sqrt(np.mean(v[:n*block].reshape(n,block)**2,axis=1));return np.r_[a,np.sqrt(np.mean(v[n*block:]**2))] if n*block<len(v) else a

def external_sidechain_duck(x,reference,threshold_db=-24.,cut_db=9.):
    """Explicit same-clock mono sidechain, 10 ms lookahead blocks and smoothing."""
    x=_audio(x);r=_audio(reference);th=_num(threshold_db,-48,-6);cut=_num(cut_db,0,18)
    if len(x)!=len(r):raise ValueError('reference clock')
    rms=_block_rms(r.astype(float),480);target=np.where(rms>=10**(th/20),10**(-cut/20),1.)
    g=np.interp(np.arange(len(x)),np.arange(len(target))*480,target)
    return _finish(x,x.astype(float)*g,min_gain=float(g.min()))

def stereo_crossfeed(x,mix=.2,delay_frames=12):
    """Delayed opposite-channel crossfeed, zero extension; no physical HRTF claim."""
    x=_audio(x,2);m=_num(mix,0,.5);d=_int(delay_frames,1,48);v=x.astype(float)
    if m==0:return _copy(x,'IDENTITY','ZERO_MIX')
    y=(1-m)*v;y[d:]+=m*v[:-d,::-1]
    return _finish(x,y,mix=m,delay_frames=d)

def rms_gain_rider(x,target_db=-24.,max_gain_db=6.,floor_db=-48.):
    """Explicit 100 ms local RMS gain, interpolated at block centers, quiet floor unchanged."""
    x=_audio(x);target=_num(target_db,-36,-12);cap=_num(max_gain_db,0,12);floor=_num(floor_db,-70,-36);v=x.astype(float);block=4800
    rms=_block_rms(v,block);db=20*np.log10(np.maximum(rms,1e-8));gdb=np.where(db>=floor,np.clip(target-db,-cap,cap),0.);centers=np.minimum(np.arange(len(db))*block+block/2,len(x)-1);g=10**(np.interp(np.arange(len(x)),centers,gdb)/20)
    return _finish(x,v*g,min_gain=float(g.min()),max_gain=float(g.max()))

def _haar_one(v,sigma,levels):
    a=v.copy();details=[]
    for _ in range(levels):
        lo=(a[::2]+a[1::2])/np.sqrt(2);hi=(a[::2]-a[1::2])/np.sqrt(2);details.append(np.sign(hi)*np.maximum(np.abs(hi)-sigma,0));a=lo
    for d in reversed(details):
        b=np.empty(len(a)*2);b[::2]=(a+d)/np.sqrt(2);b[1::2]=(a-d)/np.sqrt(2);a=b
    return a

def cycle_spun_haar(x,noise,levels=3,shifts=4):
    """Cycle-spun Haar soft shrinkage with explicit noise reference; reflect boundaries."""
    x=_audio(x);r=_audio(noise);l=_int(levels,1,4);s=_int(shifts,1,8);v=x.astype(float);p=2**l;pad=p*2;w=np.pad(v,(pad,pad+(-len(v))%p),mode='reflect');d=(r[:len(r)//2*2:2].astype(float)-r[1:len(r)//2*2:2])/np.sqrt(2);sigma=np.median(np.abs(d))/.67448975
    if sigma<1e-6:return _copy(x,'IDENTITY','ZERO_NOISE_REFERENCE')
    y=np.zeros_like(w)
    for k in range(s):y+=np.roll(_haar_one(np.roll(w,k),sigma,l),-k)
    return _finish(x,(y/s)[pad:pad+len(v)],sigma=float(sigma),shifts=s)

def damped_ring_remove(x,start,stop,hz=1000.,decay_ms=30.):
    """Explicit known damped-sinusoid model in a local span; subtract fitted ring only."""
    x=_audio(x);a=_int(start,0,len(x)-1);b=_int(stop,a+1,len(x));f=_num(hz,100,8000);tau=_num(decay_ms,5,100)
    if not 480<=b-a<=24000:raise ValueError('span length')
    t=np.arange(b-a)/SR;e=np.exp(-t/(tau/1000));B=e[:,None]*np.column_stack((np.cos(2*np.pi*f*t),np.sin(2*np.pi*f*t)));v=x.astype(float);c=np.linalg.lstsq(B,v[a:b],rcond=None)[0];ring=B@c
    if np.linalg.norm(ring)<.01:return _copy(x,'ABSTAIN','LOW_RING_ENERGY')
    y=v.copy();y[a:b]-=ring;return _finish(x,y,span=[a,b],model_rms=float(np.std(ring)))

def temporal_median_spectral(x,ratio=3.,cut_db=12.):
    """Attenuate spectral bursts above a local temporal median; centered/offline."""
    x=_audio(x);r=_num(ratio,1.5,8);g=_num(cut_db,0,18)
    _,_,Z=signal.stft(x.astype(float),fs=SR,nperseg=1024,noverlap=768);m=np.abs(Z);med=ndimage.median_filter(m,size=(1,9),mode='nearest');mask=m>r*np.maximum(med,1e-5);Z*=np.where(mask,10**(-g/20),1.)
    _,y=signal.istft(Z,fs=SR,nperseg=1024,noverlap=768);return _finish(x,y[:len(x)],attenuated_bins=int(mask.sum()))
