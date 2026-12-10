"""Known additive source controls: real solo vs synthetic periodic surrogate."""
import numpy as np
from scipy.ndimage import uniform_filter1d
from .vocal_articulation_trajectory import describe,order,RATE

def controls(x,pitch):
    x=np.asarray(x,dtype=float);pitch=np.asarray(pitch,dtype=float)
    if x.shape!=(RATE,) or pitch.shape!=x.shape or not np.isfinite(x).all() or not np.isfinite(pitch).all() or np.any((pitch<65)|(pitch>1200)):raise ValueError("1s and valid pitch track")
    env=np.sqrt(np.maximum(uniform_filter1d(x*x,size=513,mode="nearest"),0))
    phase=2*np.pi*np.cumsum(pitch)/RATE
    f=np.fft.rfftfreq(RATE,1/RATE);spec=abs(np.fft.rfft(x*np.hanning(RATE)))
    # Broad spectral-envelope estimate at median-pitch harmonics, no source identity assumption.
    smooth=uniform_filter1d(spec,size=101,mode="nearest")
    k=np.arange(1,min(24,int(7500/max(pitch)))+1);a=np.maximum(np.interp(k*np.median(pitch),f,smooth),1e-12)
    a/=np.linalg.norm(a);t=np.arange(RATE)/RATE
    out={}
    for name in ("fixed","moving"):
        y=np.zeros(RATE)
        for j,w in zip(k,a):
            weight=1 if name=="fixed" else np.exp(1.2*np.sin(2*np.pi*3*t+np.log(j)*2))
            y+=w*weight*np.sin(j*phase)
        local=np.sqrt(np.maximum(uniform_filter1d(y*y,size=513,mode="nearest"),1e-12))
        y=y/local*env
        y*=np.linalg.norm(x)/max(np.linalg.norm(y),1e-12)
        out[name]=y
    return out

def evaluate(x,pitch):
    out=[]
    for kind,y in controls(x,pitch).items():
        for bleed in (0.,.25,.5,.8):
            a=describe(x+bleed*y);b=describe(y+bleed*x)
            decision=order(a,b)
            reverse=order(b,a)
            assert (decision,reverse) in (("A","B"),("B","A"),("ABSTAIN","ABSTAIN"))
            out.append({"control":kind,"bleed":bleed,"voice_dominant":a,"surrogate_dominant":b,"decision":decision,"swapped":reverse})
    return out
