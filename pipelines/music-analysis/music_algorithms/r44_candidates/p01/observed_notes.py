"""Stationary-span YIN difference observation and bounded key-aware correction."""
import numpy as np
from scipy import signal, fft
from p02_p03_reused import _audio, Result, _scalar
from pitch import pitch_shift


def observe(x):
    x=_audio(x); n=4096; lo=80; hi=600
    # Three disjoint observations: reject changing notes rather than average them.
    values=[]
    for start in (0,(len(x)-n)//2,len(x)-n):
        z=x[start:start+n].astype(np.float64); z-=z.mean()
        if np.sqrt(np.mean(z*z))<.001: return None
        # Fixed comparison length and FFT correlation, no variable-support bias.
        m=2048; k=600; a=z[:m]; b=z[:m+k]
        corr=signal.correlate(b,a,mode='valid',method='fft')
        cs=np.r_[0.,np.cumsum(b*b)]; d=np.maximum(0.,a@a+cs[m:m+k+1]-cs[:k+1]-2*corr)
        cm=np.ones(k+1); cm[1:]=d[1:]*np.arange(1,k+1)/np.maximum(np.cumsum(d[1:]),1e-30)
        candidates=np.where((cm[80:600]<.15)&(cm[80:600]<=cm[79:599])&(cm[80:600]<=cm[81:601]))[0]
        if not len(candidates): return None
        j=int(candidates[0]+80); den=cm[j-1]-2*cm[j]+cm[j+1]
        lag=j+np.clip(.5*(cm[j-1]-cm[j+1])/den if den>1e-12 else 0.,-.5,.5)
        hz=48000/lag
        if not lo<=hz<=hi:return None
        values.append(hz)
    if 1200*np.log2(max(values)/min(values))>20:return None
    return float(np.median(values))


def render(x, allowed_notes, deadband=5.):
    x=_audio(x); deadband=_scalar(deadband,0,20)
    if not isinstance(allowed_notes,(list,tuple)) or not allowed_notes or any(type(k) is not int or not 40<=k<=84 for k in allowed_notes) or list(allowed_notes)!=sorted(set(allowed_notes)):
        raise ValueError('sorted unique MIDI notes 40–84 required')
    hz=observe(x)
    if hz is None:return Result(x.copy(),'ABSTAIN','UNSTABLE_OR_UNVOICED'),None,None
    midi=69+12*np.log2(hz/440); note=min(allowed_notes,key=lambda k:abs(k-midi)); cents=float(100*(note-midi))
    if abs(cents)>100:return Result(x.copy(),'ABSTAIN','KEY_DISTANCE'),hz,note
    if abs(cents)<=deadband:return Result(x.copy(),'IDENTITY','DEADBAND'),hz,note
    return pitch_shift(x,cents),hz,note
