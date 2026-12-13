"""Bounded fractional PSOLA and local spectral-envelope guard, generated DEV only."""
import numpy as np
from .r46_pitch_observe import observe_note

def _refuse(x, reason, **extra):
    return x.copy(), dict(state="ABSTAIN", reason=reason, **extra)

def _env(frame):
    n=4096
    mag=np.abs(np.fft.rfft(frame*np.hanning(len(frame)),n=n))
    floor=max(float(mag.max())*1e-3,1e-12)
    log=np.log(np.maximum(mag,floor))
    cep=np.fft.irfft(log,n=n)
    # Low quefrency smooth envelope, not a calibrated vocal formant estimator.
    lifter=np.zeros(n); k=np.arange(65)
    lifter[:65]=.5+.5*np.cos(np.pi*k/65)
    lifter[-64:]=lifter[1:65][::-1]
    return np.fft.rfft(cep*lifter).real

def _measure(a,b):
    freqs=np.fft.rfftfreq(4096,1/48000)
    band=(freqs>=300)&(freqs<=4000)
    ea,eb=_env(a),_env(b)
    weight=np.exp(2*(ea[band]-np.max(ea[band])))
    diff=(ea[band]-eb[band])*20/np.log(10)
    # Remove level: this is spectral shape error, not loudness.
    diff-=np.average(diff,weights=weight)
    return float(np.sqrt(np.average(diff*diff,weights=weight)))

def _envelope_correct(x,y):
    """Bounded time-varying cepstral-envelope equalization on overlapping frames."""
    n=2048;hop=512; win=np.sqrt(np.hanning(n))
    acc=np.zeros(len(y)); weight=np.zeros(len(y)); gains=[]
    for k in range(0,len(y)-n+1,hop):
        a=x[k:k+n];b=y[k:k+n]
        ea,eb=_env(a),_env(b); delta=ea-eb
        f=np.fft.rfftfreq(4096,1/48000)
        band=(f>=300)&(f<=4000)
        # No global gain correction; bounded smooth frequency response.
        delta-=np.median(delta[band])
        taper=np.clip((f-150)/150,0,1)*np.clip((6000-f)/2000,0,1)
        db=np.clip(delta*20/np.log(10),-3,3)*taper
        z=np.fft.irfft(np.fft.rfft(b*win,n=4096)*10**(db/20),n=4096)[:n]
        acc[k:k+n]+=z*win;weight[k:k+n]+=win*win
        gains.append(float(np.max(np.abs(db))))
    out=y.copy();ok=weight>.1;out[ok]=acc[ok]/weight[ok]
    return out,max(gains,default=0.)

def _errors(x,y):
    return [_measure(x[i:i+2048],y[i:i+2048]) for i in range(1024,len(x)-3072,1024)]

def render_adaptive(pcm,start,stop,target_hz,*,strength=1.,editable,protected=(),generated_dev=False,envelope_guard=True):
    x=np.asarray(pcm)
    if x.dtype!=np.dtype("<f4") or x.ndim!=1 or not 4800<=len(x)<=1440000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError("invalid PCM")
    if generated_dev is not True:
        return _refuse(x,"GENERATED_SCOPE_REQUIRED")
    if isinstance(strength,(bool,np.bool_)) or not isinstance(strength,(int,float,np.integer,np.floating)) or not np.isfinite(strength) or not 0<=strength<=1:
        return _refuse(x,"INVALID_STRENGTH")
    if isinstance(target_hz,(bool,np.bool_)) or not isinstance(target_hz,(int,float,np.integer,np.floating)) or not np.isfinite(target_hz) or not 80<=target_hz<=600:
        return _refuse(x,"EXPLICIT_TARGET_REQUIRED")
    if envelope_guard is not True:
        return _refuse(x,"ENVELOPE_GUARD_REQUIRED")
    def valid_span(v):
        return isinstance(v,(list,tuple)) and len(v)==2 and all(type(i) is int for i in v) and 0<=v[0]<v[1]<=len(x)
    if not valid_span(editable) or not isinstance(protected,(list,tuple)) or not all(valid_span(v) for v in protected):
        return _refuse(x,"INVALID_PROTECTION")
    obs=observe_note(x,start,stop)
    if obs["state"]!="PROPOSAL":
        return _refuse(x,obs["reason"])
    p=obs["pitch_rows"];m=obs["marks"];d=np.diff(m)
    c=obs["confidence"]
    offset=1200*np.log2(p[:,1]/target_hz); center=float(np.median(offset))
    if np.min(c)<.85 or np.max(np.abs(offset-center))>150 or np.max(np.abs(np.diff(offset)))>100:
        return _refuse(x,"UNQUALIFIED_OBSERVATION")
    if abs(center)>80:
        return _refuse(x,"UNQUALIFIED_OFFSET")
    # Strength is explicit; reduce it when periodicity is less reliable.
    reliability=float(np.clip((np.min(c)-.85)/.10,0,1))
    shift=-center*float(strength)*reliability
    if abs(shift)<2:
        return x.copy(),{"state":"NO_CHANGE","shift_cents":shift}
    if abs(shift)>50:
        return _refuse(x,"SHIFT_OUTSIDE_BOUND",shift_cents=shift)
    a,b=int(m[1]),int(m[-2]);n=b-a
    if a<editable[0] or b>editable[1] or any(i<b and j>a for i,j in protected):
        return _refuse(x,"PROTECTION_OVERLAP")
    pred=np.interp((m[:-1]+m[1:])/2,p[:,0],p[:,1])
    if np.max(np.abs(1200*np.log2((48000/d)/pred)))>100:
        return _refuse(x,"MARK_F0_CONFLICT")
    if not 9600<=n<=144000:
        return _refuse(x,"INVALID_SUPPORT")
    period=np.r_[d[0],(d[:-1]+d[1:])/2,d[-1]]
    ratio=2**(shift/1200);acc=np.zeros(n);weight=np.zeros(n)
    t=float(m[0])
    while t<=m[-1]:
        k=int(np.argmin(np.abs(m-t)));radius=int(round(1.15*period[k]))
        dst=int(round(t));src=int(m[k])
        lo=max(-radius,a-dst,-src);hi=min(radius+1,b-dst,len(x)-src)
        if hi>lo:
            z=np.arange(lo,hi);w=.5+.5*np.cos(np.pi*z/radius);idx=dst+z-a
            acc[idx]+=x[src+z]*w;weight[idx]+=w
        t+=float(np.interp(t,m,period))/ratio
    if np.min(weight)<1e-6:
        return _refuse(x,"INSUFFICIENT_OVERLAP")
    raw=acc/weight; original=x[a:b].astype(float)
    e0=_errors(original,raw)
    corrected,maxgain=_envelope_correct(original,raw)
    e1=_errors(original,corrected)
    if not e0 or not e1:
        return _refuse(x,"ENVELOPE_SUPPORT")
    # Protect worst local region, not just whole-note mean.
    use=bool(np.max(e1)<np.max(e0) and np.mean(e1)<np.mean(e0))
    chosen=corrected if use else raw
    err=e1 if use else e0
    if max(err)>4.0:
        return _refuse(x,"ENVELOPE_DRIFT",raw_max_db=max(e0),corrected_max_db=max(e1))
    fade=min(960,n//4);g=np.ones(n);edge=.5-.5*np.cos(np.pi*np.arange(fade)/(fade-1))
    g[:fade]=edge;g[-fade:]=edge[::-1]
    y=x.copy();y[a:b]=((1-g)*original+g*chosen).astype("<f4")
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:
        return _refuse(x,"UNSAFE_OUTPUT")
    return y,{"state":"RENDERED_GENERATED","route":"FRACTIONAL_PSOLA","shift_cents":shift,"strength":float(strength),"periodicity_weight":reliability,"support":[a,b],"raw_max_shape_db":max(e0),"corrected_max_shape_db":max(e1),"selected_max_shape_db":max(err),"envelope_correction_used":use,"max_equalizer_gain_db":maxgain,"formant":"SPECTRAL_ENVELOPE_PROXY_ONLY"}
