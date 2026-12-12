"""Reference all-pole spectral ratio with residual-scale normalization.
Offline stationary stochastic-excitation candidate; not natural voice qualification.
"""
from dataclasses import dataclass
import numpy as np
from scipy import signal, linalg, fft

@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str


def _check(x):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:raise ValueError('normalized 48k mono float32 0.25–10s')


def _model(x, order):
    z=x.astype(np.float64); z-=z.mean(); n=len(z)
    if np.sqrt(np.mean(z*z))<1e-4:return None
    r=np.array([np.dot(z[:n-k],z[k:])/n for k in range(order+1)])
    r[0]*=1.0001
    a=np.r_[1.,linalg.solve_toeplitz(r[:-1],-r[1:])]
    if np.max(np.abs(np.roots(a)))>=.995:return None
    return a


def render(x, reference, order=12, cap_db=9.):
    _check(x); _check(reference)
    if type(order) is not int or not 4<=order<=24 or isinstance(cap_db,bool) or not isinstance(cap_db,(float,int)) or not 0<=cap_db<=12:raise ValueError('order 4–24; cap 0–12')
    def abstain(reason):return Result(x.copy(),'ABSTAIN',reason)
    if cap_db==0 or np.array_equal(x,reference):return Result(x.copy(),'IDENTITY','NEUTRAL')
    a=_model(x,order); b=_model(reference,order)
    if a is None or b is None:return abstain('MODEL_SUPPORT')
    # Log magnitude ratio of all-pole responses; remove mean in 200–6000 Hz.
    f=np.linspace(0,24000,2049); _,ha=signal.freqz(a,worN=f,fs=48000); _,hb=signal.freqz(b,worN=f,fs=48000)
    gain=20*np.log10(np.maximum(abs(ha),1e-12)/np.maximum(abs(hb),1e-12)); gain-=np.mean(gain[(f>=200)&(f<=6000)])
    gain=np.clip(gain,-cap_db,cap_db)*np.clip((10000-f)/4000,0,1)
    if np.max(np.abs(gain))<.05:return Result(x.copy(),'IDENTITY','NEAR_NEUTRAL')
    pad=2048; z=np.pad(x.astype(np.float64),pad,mode='reflect'); freq=fft.rfftfreq(len(z),1/48000)
    y=fft.irfft(fft.rfft(z)*10**(np.interp(freq,f,gain)/20),n=len(z))[pad:pad+len(x)]
    w=.5-.5*np.cos(np.linspace(0,np.pi,480)); y[:480]=x[:480]*(1-w)+y[:480]*w;y[-480:]=y[-480:]*(1-w)+x[-480:]*w
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:return abstain('OUTPUT_RANGE')
    return Result(y.astype(np.float32),'RENDERED','OK')
