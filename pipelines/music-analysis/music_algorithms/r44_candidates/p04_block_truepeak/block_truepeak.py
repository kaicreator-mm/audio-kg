"""Offline 48k base-rate linked gain; finite-grid peak guard, not certified dBTP.
8x detector / independent 16x longer interpolation guard. No global fallback.
"""
from dataclasses import dataclass
from functools import lru_cache
import numpy as np
from scipy import signal

SR=48000
BLOCK=240
CHUNK=BLOCK*128
HALO=32

@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    input_peak: float
    candidate_peak: float
    minimum_gain: float

@lru_cache(maxsize=2)
def _kernel(up):
    # Separate finite interpolation filters; explicit support <= HALO.
    half= (12 if up==8 else 24)*up
    return signal.firwin(2*half+1,1/up,window=('kaiser',8.0 if up==8 else 12.0))

def _upsample(x,up):
    return signal.resample_poly(x.astype(np.float64),up,1,axis=0,window=_kernel(up),padtype='constant')

def _chunks(x,up,chunk):
    for a in range(0,len(x),chunk):
        b=min(a+chunk,len(x)); l=max(0,a-HALO); r=min(len(x),b+HALO)
        z=_upsample(x[l:r],up)
        yield z[(a-l)*up:(b-l)*up]

def _meter(x,chunk=CHUNK):
    return max(float(np.max(np.abs(z))) for z in _chunks(x,16,chunk))

def _block_peaks(x,chunk=CHUNK):
    if chunk%BLOCK: raise ValueError('chunk must align with detector blocks')
    result=[]
    for z in _chunks(x,8,chunk):
        a=np.max(np.abs(z),axis=1) if z.ndim==2 else np.abs(z)
        n=BLOCK*8
        result.extend(np.max(a[:len(a)//n*n].reshape(-1,n),axis=1))
        if len(a)%n: result.append(float(np.max(a[len(a)//n*n:])))
    return np.asarray(result)

def _gain(peaks,n,cap):
    # Blockwise minimum gain, one adjacent block each side. Smooth ramps
    # never exceed that block's target. No processing in the oversampled domain.
    target=np.minimum(1.,cap*10**(-.25/20)/np.maximum(peaks,1e-30))
    left=np.minimum(target,np.r_[target[0],target[:-1]])
    right=np.minimum(target,np.r_[target[1:],target[-1]])
    gain=np.empty(n,np.float64)
    for j,t in enumerate(target):
        a=j*BLOCK;b=min(a+BLOCK,n);m=b-a; k=min(BLOCK//2,m//2)
        gain[a:b]=t
        if k:
            gain[a:a+k]=np.linspace(left[j],t,k,endpoint=False)
            gain[b-k:b]=np.linspace(t,right[j],k+1)[1:]
        elif m: gain[a:b]=min(left[j],t,right[j])
    return gain

def render(x,ceiling_dbtp=-1.,*,_chunk=CHUNK):
    """Input normalized finite float32 mono/stereo, 48k, 240..480000 frames.
    RENDERED means measured 16x finite-grid ceiling; ABSTAIN is original
    potentially over-ceiling audio, never a valid limited output.
    """
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim not in (1,2) or (x.ndim==2 and x.shape[1] not in (1,2)) or not 240<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError('normalized mono/stereo float32 48k required')
    if isinstance(ceiling_dbtp,(bool,np.bool_)) or not isinstance(ceiling_dbtp,(int,float,np.integer,np.floating)) or not np.isfinite(ceiling_dbtp) or not -12<=ceiling_dbtp<=0:
        raise ValueError('ceiling outside [-12,0]')
    cap=10**(ceiling_dbtp/20)
    inp=_meter(x,_chunk)
    if inp<=cap: return Result(x.copy(),'IDENTITY','BELOW_GUARD',inp,inp,1.)
    g=_gain(_block_peaks(x,_chunk),len(x),cap)
    y=(x*(g[:,None] if x.ndim==2 else g)).astype(np.float32)
    out=_meter(y,_chunk)
    if not np.isfinite(out) or out>cap or np.max(np.abs(y))>1:
        return Result(x.copy(),'ABSTAIN','OUTPUT_GUARD',inp,out,float(g.min()))
    return Result(y,'RENDERED','OK',inp,out,float(g.min()))
