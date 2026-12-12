"""Bounded offline DSP candidates; 48 kHz normalized float32; not active ACUs."""
from dataclasses import dataclass
import numpy as np
from scipy import signal
SR = 48000

@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    detail: dict

def _audio(x, channels=1):
    if (not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=(1 if channels==1 else 2)
        or (channels==2 and x.shape[1]!=2) or not 12000<=len(x)<=480000
        or not np.isfinite(x).all() or np.max(np.abs(x))>1):
        raise ValueError('48k normalized float32 .25–10s, declared channels')
    return x

def _num(x,lo,hi):
    if isinstance(x,(bool,np.bool_)) or not isinstance(x,(int,float,np.integer,np.floating)) or not np.isfinite(x) or not lo<=x<=hi:raise ValueError('parameter bounds')
    return float(x)

def _copy(x,status,reason,**detail):return Result(x.copy(),status,reason,detail)
def _finish(x,y,**detail):
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:return _copy(x,'ABSTAIN','OUTPUT_RANGE',**detail)
    return Result(y.astype(np.float32),'RENDERED','OK',detail)

def cepstral_f0(x, low_hz=80., high_hz=500., min_prominence=4.):
    """Stationary window log-spectrum periodicity; read-only, not general pitch truth."""
    x=_audio(x);lo=_num(low_hz,60,200);hi=_num(high_hz,250,800);p=_num(min_prominence,2,20)
    n=8192; center=len(x)//2; v=x[center-n//2:center+n//2].astype(float); v-=v.mean()
    if np.std(v)<.005:return _copy(x,'ABSTAIN','LOW_ENERGY')
    mag=np.abs(np.fft.rfft(v*np.hanning(n))); peaks,_=signal.find_peaks(mag,height=mag.max()*.05,distance=3)
    if len(peaks)<3:return _copy(x,'ABSTAIN','SPARSE_PARTIALS')
    c=np.fft.irfft(np.log(np.maximum(mag,mag.max()*1e-5)),n); a=int(np.ceil(SR/hi));b=int(np.floor(SR/lo));segment=c[a:b+1];k=a+int(np.argmax(segment));prom=(c[k]-np.median(segment))/(np.median(np.abs(segment-np.median(segment)))+1e-12)
    if prom<p:return _copy(x,'ABSTAIN','LOW_PROMINENCE',prominence=float(prom))
    den=c[k-1]-2*c[k]+c[k+1];delta=0 if den==0 else .5*(c[k-1]-c[k+1])/den
    return _copy(x,'OBSERVED','CEPSTRAL_PERIOD',f0_hz=float(SR/(k+delta)),prominence=float(prom))

def _harmonic_basis(frames,f0,count):
    phase=2*np.pi*f0/SR*np.asarray(frames)[:,None]*np.arange(1,count+1)[None,:]
    return np.concatenate((np.cos(phase),np.sin(phase)),axis=1)

def harmonic_gain(x,f0_hz,gains_db):
    """Explicit harmonic gain editing on stationary span; residual remains unchanged."""
    x=_audio(x);f=_num(f0_hz,80,500);g=np.asarray(gains_db,dtype=float)
    if g.ndim!=1 or not 1<=len(g)<=12 or not np.isfinite(g).all() or np.any((g< -12)|(g>6)):raise ValueError('gain list')
    if np.all(g==0):return _copy(x,'IDENTITY','ZERO_GAIN')
    n=12000; b=_harmonic_basis(np.arange(n),f,len(g));coef=np.linalg.lstsq(b,x[:n].astype(float),rcond=None)[0];
    # Two independent windows must agree on the represented harmonic model.
    end=_harmonic_basis(np.arange(len(x)-n,len(x)),f,len(g));other=np.linalg.lstsq(end,x[-n:].astype(float),rcond=None)[0]
    if np.linalg.norm(coef)<.01 or np.linalg.norm(other-coef)>.15*np.linalg.norm(coef):return _copy(x,'ABSTAIN','UNSTABLE_HARMONICS')
    delta=coef*np.tile(10**(g/20)-1,2);y=x.astype(float)
    for i in range(0,len(x),8192):y[i:i+8192]+=_harmonic_basis(np.arange(i,min(i+8192,len(x))),f,len(g))@delta
    return _finish(x,y,gains_db=g.tolist())

def allpass_delay(x,delay_frames=.5):
    """First-order causal allpass, fractional group delay at DC only; zero state."""
    x=_audio(x);d=_num(delay_frames,.1,.9);a=(1-d)/(1+d)
    return _finish(x,signal.lfilter([a,1.],[1.,a],x.astype(float)),delay_dc_frames=d)

def envelope_lag(x,reference,max_lag_blocks=20):
    """Read-only coarse RMS-envelope lag on aligned clocks, no waveform phase claim."""
    x=_audio(x);r=_audio(reference)
    if len(x)!=len(r) or type(max_lag_blocks) is not int or not 1<=max_lag_blocks<=40:raise ValueError('lag geometry')
    block=480;n=len(x)//block
    a=np.sqrt(np.mean(x[:n*block].astype(float).reshape(n,block)**2,axis=1));b=np.sqrt(np.mean(r[:n*block].astype(float).reshape(n,block)**2,axis=1))
    if min(np.std(a),np.std(b))<.005:return _copy(x,'ABSTAIN','FLAT_ENVELOPE')
    scores=[]
    for k in range(-max_lag_blocks,max_lag_blocks+1):
        aa=a[max(k,0):min(n,n+k)];bb=b[max(-k,0):min(n,n-k)]
        scores.append(float(np.corrcoef(aa,bb)[0,1]) if len(aa)>8 and min(np.std(aa),np.std(bb))>1e-6 else -1.)
    i=int(np.argmax(scores));k=i-max_lag_blocks
    if scores[i]<.85 or (len(scores)>1 and scores[i]-max(s for j,s in enumerate(scores) if j!=i)<.01):return _copy(x,'ABSTAIN','AMBIGUOUS_ENVELOPE',score=scores[i])
    return _copy(x,'OBSERVED','COARSE_ENVELOPE_LAG',lag_frames=k*block,score=scores[i])

def equal_power_pan(x,pan=0.):
    """Explicit mono-to-stereo equal-power pan, not spatial inference."""
    x=_audio(x);p=_num(pan,-1,1);theta=(p+1)*np.pi/4
    return _finish(x,x.astype(float)[:,None]*np.array([np.cos(theta),np.sin(theta)]),pan=p)

def invert_polarity(x,channel=1):
    """Explicit single-channel polarity inversion; no automatic polarity judgement."""
    x=_audio(x,2)
    if type(channel) is not int or channel not in (0,1):raise ValueError('channel')
    y=x.copy();y[:,channel]*=-1
    return Result(y,'RENDERED','OK',dict(channel=channel))

def complementary_shelf(x,cutoff_hz=500.,gain_db=-6.,side='low'):
    """Causal complementary first-order shelf (not a peaking filter)."""
    x=_audio(x);f=_num(cutoff_hz,100,8000);g=_num(gain_db,-12,6)
    if side not in ('low','high'):raise ValueError('side')
    if g==0:return _copy(x,'IDENTITY','ZERO_GAIN')
    b,a=signal.butter(1,f,fs=SR);v=x.astype(float);low=signal.lfilter(b,a,v);band=low if side=='low' else v-low
    return _finish(x,v+(10**(g/20)-1)*band,side=side)

def _ms_block_gain(ms,threshold,ratio,block=480):
    n=len(ms)//block; full=ms[:n*block].reshape(n,block,2)
    rms=np.sqrt(np.mean(full*full,axis=1))
    if n*block<len(ms):
        tail=ms[n*block:];rms=np.vstack((rms,np.sqrt(np.mean(tail*tail,axis=0))))
    db=20*np.log10(np.maximum(rms,1e-12));g=10**(-np.maximum(db-threshold,0)*(1-1/ratio)/20)
    return ms*np.repeat(g,block,axis=0)[:len(ms)],g

def mid_side_compress(x,mid_threshold_db=-18.,side_threshold_db=-18.,ratio=3.):
    """Independent mid/side block RMS gain, no stereo-image preservation guarantee."""
    x=_audio(x,2);threshold=np.array([_num(mid_threshold_db,-36,-6),_num(side_threshold_db,-36,-6)]);r=_num(ratio,1,6)
    if r==1:return _copy(x,'IDENTITY','RATIO_ONE')
    v=x.astype(float);ms=np.column_stack(((v[:,0]+v[:,1])*.5,(v[:,0]-v[:,1])*.5));out,gains=_ms_block_gain(ms,threshold,r)
    return _finish(x,np.column_stack((out[:,0]+out[:,1],out[:,0]-out[:,1])),minimum_gain=np.min(gains,axis=0).tolist())

def stereo_covariance_denoise(x,noise,strength=1.):
    """Stationary two-channel covariance LMMSE; explicit noise-only reference required."""
    x=_audio(x,2);noise=_audio(noise,2);s=_num(strength,0,1)
    if s==0:return _copy(x,'IDENTITY','ZERO_STRENGTH')
    v=x.astype(float);n=noise.astype(float);cx=v.T@v/len(v);cn=n.T@n/len(n);e,u=np.linalg.eigh(cx-s*cn);cs=(u*np.maximum(e,0))@u.T;reg=max(np.trace(cx)*1e-8,1e-12)
    if np.trace(cx)<1e-8 or np.trace(cn)<1e-10:return _copy(x,'ABSTAIN','LOW_ENERGY')
    gain=np.linalg.solve(cx+reg*np.eye(2),cs.T).T
    return _finish(x,v@gain.T,gain=gain.tolist())

def explicit_median_click(x,spans,radius=5):
    """Explicit short isolated impulse masks; median of unmasked local neighbours."""
    x=_audio(x)
    if type(radius) is not int or not 3<=radius<=16 or not isinstance(spans,(tuple,list)) or len(spans)>128:raise ValueError('support')
    last=0;clean=[]
    for a,b in spans:
        if type(a) is not int or type(b) is not int or not 1<=b-a<=3 or a-radius<last or b+radius>len(x):raise ValueError('span geometry')
        clean.append((a,b));last=b+radius
    if not clean:return _copy(x,'IDENTITY','NO_SPANS')
    y=x.copy()
    for a,b in clean:
        near=np.r_[x[a-radius:a],x[b:b+radius]]
        if np.ptp(near)>.15:return _copy(x,'ABSTAIN','NONSMOOTH_CONTEXT')
        y[a:b]=np.median(near)
    return Result(y,'RENDERED','OK',dict(spans=clean))
