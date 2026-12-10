"""Explicit reference spectral-envelope compensation candidate; not formant truth."""
import hashlib
import numpy as np
from scipy.signal import stft,istft
from scipy.ndimage import gaussian_filter1d

def compensate_envelope(pcm, reference=None, start=None, stop=None, *, explicit_dev=False):
    x=np.asarray(pcm)
    def valid(v):return v.dtype==np.dtype("<f4") and v.ndim==1 and 4800<=len(v)<=1440000 and np.isfinite(v).all() and np.max(np.abs(v))<=1
    if not valid(x):raise ValueError("bounded normalized PCM")
    if explicit_dev is not True:
        return x.copy(),{"route":"NO_CHANGE"}
    ref=np.asarray(reference)
    if not valid(ref) or ref.shape!=x.shape:raise ValueError("aligned reference")
    if type(start) is not int or type(stop) is not int or not 0<=start<stop<=len(x) or not 9600<=stop-start<=144000:raise ValueError("local support")
    a=x[start:stop].astype(float); b=ref[start:stop].astype(float)
    if np.array_equal(a,b):return x.copy(),{"route":"NO_CHANGE"}
    opts=dict(fs=48000,nperseg=2048,noverlap=1536)
    _,_,z=stft(a,**opts); _,_,r=stft(b,**opts)
    floor=max(float(np.max(np.abs(z))),float(np.max(np.abs(r))))*1e-3
    if floor<=1e-8:raise ValueError("insufficient signal")
    # Smooth magnitude in frequency and time; suppress unreliable low-energy ratios.
    l=np.log(np.maximum(np.abs(r),floor))-np.log(np.maximum(np.abs(z),floor))
    # Energy-weighted smoothing: silence bins must not dilute supported harmonics.
    reliability=np.minimum(np.abs(r),np.abs(z))
    reliability=np.where(reliability>floor,reliability,0.)
    smooth=lambda a:gaussian_filter1d(gaussian_filter1d(a,8,axis=0),1,axis=1)
    w=smooth(reliability)
    gain=np.divide(smooth(l*reliability),w,out=np.zeros_like(l),where=w>floor*1e-3)
    cap=3*np.log(10)/20
    gain=np.clip(gain,-cap,cap)
    _,v=istft(z*np.exp(gain),**opts)
    if len(v)<len(a):raise ValueError("reconstruction length")
    fade=min(960,len(a)//4); w=np.ones(len(a)); edge=.5-.5*np.cos(np.pi*np.arange(fade)/(fade-1)); w[:fade]=edge;w[-fade:]=edge[::-1]
    y=x.copy(); y[start:stop]=((1-w)*a+w*v[:len(a)]).astype("<f4")
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:raise ValueError("unsafe peak")
    return y,{"route":"DEV_REFERENCE_ENVELOPE_COMPENSATION","start":start,"stop":stop,"frames":len(y),"fade_frames":fade,"max_gain_db":float(np.max(np.abs(gain))*20/np.log(10)),"input_sha256":hashlib.sha256(x.tobytes()).hexdigest(),"reference_sha256":hashlib.sha256(ref.tobytes()).hexdigest(),"output_sha256":hashlib.sha256(y.tobytes()).hexdigest(),"formant_truth":"NOT_ASSESSED"}
