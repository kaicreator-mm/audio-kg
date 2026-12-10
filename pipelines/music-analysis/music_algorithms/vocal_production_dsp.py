"""Explicit bounded C01 mono 48k DEV vocal processing primitives.
No automatic preset, makeup gain, perceptual or true-peak qualification.
"""
import hashlib
import numpy as np
from scipy.signal import butter, sosfilt, lfilter

RATE=48000
CEILING=10**(-3/20)

def _pcm(pcm):
    x=np.asarray(pcm)
    if x.dtype!=np.dtype("<f4") or x.ndim!=1 or not 4800<=len(x)<=1440000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError("bounded normalized mono48k float32 PCM")
    return x

def _out(y):
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:
        raise ValueError("unsafe peak")
    return y.astype("<f4")

def _db(x):return 20*np.log10(np.maximum(x,1e-10))

def _stats(x,y,gain=None):
    q={"input_peak":float(np.max(np.abs(x))),"output_peak":float(np.max(np.abs(y))),"changed_samples":int(np.count_nonzero(x!=y))}
    if gain is not None:
        q.update(min_gain_db=float(_db(np.min(gain))),attenuated_samples=int(np.count_nonzero(gain<.999)))
    return q

def highpass(pcm):
    x=_pcm(pcm)
    y=_out(sosfilt(butter(2,80,btype="highpass",fs=RATE,output="sos"),x.astype(float)))
    return y,_stats(x,y)

def compressor(pcm):
    x=_pcm(pcm); a=np.abs(x.astype(float))
    # Attack/release detector and static 3:1 curve; no makeup.
    attack=np.exp(-1/(RATE*.010)); release=np.exp(-1/(RATE*.100))
    e=np.empty(len(x)); prev=0.
    for i,v in enumerate(a):
        k=attack if v>prev else release
        prev=k*prev+(1-k)*v;e[i]=prev
    over=np.maximum(_db(e)+18,0)
    gain=10**(-over*(1-1/3)/20)
    y=_out(x*gain)
    return y,_stats(x,y,gain)

def _smooth_energy(x,ms):
    a=np.exp(-1/(RATE*ms/1000))
    return lfilter([1-a],[1,-a],x*x)

def deesser(pcm):
    x=_pcm(pcm); v=x.astype(float)
    # Zero-phase reference band via centered FIR; exact complementary remainder.
    from scipy.signal import firwin, fftconvolve
    h=firwin(257,[5000,9000],pass_zero=False,fs=RATE)
    band=fftconvolve(v,h,mode="same")
    full_e=_smooth_energy(v,15); band_e=_smooth_energy(band,15)
    ratio=np.divide(band_e,np.maximum(full_e,1e-10))
    # Explicit fixed trigger, not detected phonetic sibilance.
    attenuation=np.clip((ratio-.15)/.35,0,1)*6
    gain=10**(-attenuation/20)
    y=_out(v-band*(1-gain))
    return y,_stats(x,y,gain)

def limiter(pcm):
    x=_pcm(pcm); a=np.abs(x.astype(float))
    gain=np.minimum(1.,CEILING/np.maximum(a,1e-10))
    y=(x.astype(float)*gain).astype("<f4")
    # Conservative float32 ceiling; prevent rounding above the stated cap.
    cap=np.nextafter(np.float32(CEILING),np.float32(0))
    y=np.clip(y,-cap,cap).astype("<f4")
    return y,_stats(x,y,gain)

def render_vocal(pcm, recipe=None, *, explicit_dev=False):
    x=_pcm(pcm)
    if explicit_dev is not True or recipe is None:
        return x.copy(),{"route":"NO_CHANGE","frames":len(x)}
    allowed={"highpass":highpass,"compressor":compressor,"deesser":deesser,"limiter":limiter}
    if type(recipe) not in (tuple,list) or not 1<=len(recipe)<=4 or any(type(k) is not str or k not in allowed for k in recipe) or len(set(recipe))!=len(recipe):
        raise ValueError("explicit unique supported stages")
    y=x.copy(); stages=[]
    for k in recipe:
        y,q=allowed[k](y);stages.append(dict(q,stage=k))
    if len(y)!=len(x):raise RuntimeError("length")
    return y,{"route":"DEV_EXPLICIT_VOCAL_CHAIN","recipe":list(recipe),"frames":len(y),"stages":stages,"input_sha256":hashlib.sha256(x.tobytes()).hexdigest(),"output_sha256":hashlib.sha256(y.tobytes()).hexdigest(),"true_peak":"NOT_ASSESSED","perceptual_quality":"NOT_ASSESSED"}
