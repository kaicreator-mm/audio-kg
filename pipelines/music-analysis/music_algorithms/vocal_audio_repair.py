"""Bounded explicit C02 repair primitives; no automatic defect classification."""
import hashlib
import numpy as np
from scipy.signal import stft,istft
from scipy.ndimage import gaussian_filter1d
from .vocal_production_dsp import _pcm

def _receipt(x,y,route,**kw):
    if len(y)!=len(x) or not np.isfinite(y).all() or np.max(abs(y))>1:
        raise ValueError("unsafe repair output")
    y=y.astype("<f4")
    return y,dict(route=route,frames=len(x),input_sha256=hashlib.sha256(x.tobytes()).hexdigest(),output_sha256=hashlib.sha256(y.tobytes()).hexdigest(),**kw)

def reduce_stationary_noise(pcm, noise_profile=None, *, explicit_dev=False):
    x=_pcm(pcm)
    if explicit_dev is not True:return _receipt(x,x.copy(),"NO_CHANGE")
    ref=_pcm(noise_profile)
    if len(ref)<24000 or np.mean(ref.astype(float)**2)<=1e-12:raise ValueError("independent noise profile required")
    opts=dict(fs=48000,nperseg=1024,noverlap=768)
    _,_,z=stft(x.astype(float),**opts);_,_,n=stft(ref.astype(float),**opts)
    noise=np.mean(abs(n)**2,axis=1,keepdims=True)
    power=gaussian_filter1d(abs(z)**2,1.5,axis=1)
    gain=np.sqrt(np.clip(1-noise/np.maximum(power,1e-14),.04,1.))
    gain=gaussian_filter1d(gain,1.,axis=0)
    _,v=istft(z*gain,**opts)
    if len(v)<len(x):raise ValueError("length")
    return _receipt(x,v[:len(x)],"DEV_STATIONARY_NOISE_PROFILE",profile_sha256=hashlib.sha256(ref.tobytes()).hexdigest(),min_gain=float(gain.min()),mean_gain=float(gain.mean()))

def _runs(mask):
    edges=np.flatnonzero(np.diff(np.r_[False,mask,False].astype(np.int8)))
    return [(int(a),int(b)) for a,b in zip(edges[::2],edges[1::2])]

def _interpolate(x,runs,max_run,route):
    y=x.copy(); accepted=[];skipped=[]
    for a,b in runs:
        if a<2 or b+1>=len(x) or not 1<=b-a<=max_run:
            skipped.append([a,b]);continue
        # Interpolate between two intact neighboring samples using their one-sided slopes.
        left=float(x[a-1]);right=float(x[b]);span=b-a+1
        dl=float(x[a-1])-float(x[a-2]);dr=float(x[b+1])-float(x[b])
        u=np.arange(1,span)/span
        v=(2*u**3-3*u**2+1)*left+(u**3-2*u**2+u)*span*dl+(-2*u**3+3*u**2)*right+(u**3-u**2)*span*dr
        if np.max(abs(v))>1:
            skipped.append([a,b]);continue
        y[a:b]=v.astype("<f4");accepted.append([a,b])
    return _receipt(x,y,route,repaired_runs=len(accepted),skipped_runs=len(skipped),repaired_samples=sum(b-a for a,b in accepted),skipped_samples=sum(b-a for a,b in skipped))

def repair_clipping(pcm, threshold=None, *, explicit_dev=False):
    x=_pcm(pcm)
    if explicit_dev is not True:return _receipt(x,x.copy(),"NO_CHANGE")
    if isinstance(threshold,(bool,np.bool_)) or not isinstance(threshold,(int,float,np.integer,np.floating)) or not np.isfinite(threshold) or not .05<=threshold<=.95:
        raise ValueError("explicit clipping threshold")
    if np.max(abs(x))>threshold+1e-6:raise ValueError("threshold inconsistent with PCM")
    mask=abs(x)>=np.float32(threshold)
    return _interpolate(x,_runs(mask),64,"DEV_SHORT_CLIP_INTERPOLATION")

def repair_clicks(pcm, runs=None, *, explicit_dev=False):
    x=_pcm(pcm)
    if explicit_dev is not True:return _receipt(x,x.copy(),"NO_CHANGE")
    if type(runs) not in (tuple,list) or not 1<=len(runs)<=1024:raise ValueError("explicit click intervals")
    prev=-2
    for r in runs:
        if type(r) not in (tuple,list) or len(r)!=2 or any(type(k) is not int for k in r):raise ValueError("integer interval")
        a,b=r
        if not 2<=a<b<=len(x)-2 or b-a>8 or a-prev<4:raise ValueError("unsupported or overlapping click intervals")
        prev=b
    return _interpolate(x,runs,8,"DEV_EXPLICIT_CLICK_INTERPOLATION")
