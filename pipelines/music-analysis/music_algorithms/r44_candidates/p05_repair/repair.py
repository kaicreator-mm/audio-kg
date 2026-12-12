"""Independent source-free P05 primitives, not an active ACU or C02 replay.
All sample coordinates are half-open, 48 kHz mono normalized float32.
"""
from dataclasses import dataclass
import numpy as np
from scipy import signal, fft, ndimage
SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str

def audio(x):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError('normalized finite mono float32, 0.25–10s at 48k')
    return x

def scalar(v,lo,hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi: raise ValueError('parameter out of bounds')
    return float(v)

def finish(x,y):
    if not np.isfinite(y).all() or np.max(np.abs(y))>1: return Result(x.copy(),'ABSTAIN','OUTPUT_RANGE')
    return Result(y.astype(np.float32),'RENDERED','OK')

def regions(mask):
    q=np.diff(np.r_[False,mask,False].astype(np.int8)); return list(zip(np.flatnonzero(q==1).tolist(),np.flatnonzero(q==-1).tolist()))

def detect_plateaus(x, ceiling=.8, min_run=3):
    """Read-only signed flat-top candidate evidence; not a defect classifier."""
    x=audio(x); ceiling=scalar(ceiling,.2,1)
    if type(min_run) is not int or not 3<=min_run<=64: raise ValueError('min_run')
    hits=[]
    for polarity in (1,-1):
        for a,b in regions(np.abs(x-polarity*ceiling)<=2e-6):
            if b-a>=min_run: hits.append((a,b,polarity))
    return sorted(hits)

def denoise_reference_wiener(x, noise, strength=1.):
    """Known stationary noise-only reference, bounded STFT Wiener gain."""
    x=audio(x); noise=audio(noise); strength=scalar(strength,0,2)
    if strength==0 or not np.any(noise): return Result(x.copy(),'IDENTITY','NEUTRAL')
    n=1024; h=256
    _,_,z=signal.stft(x.astype(float),fs=SR,nperseg=n,noverlap=n-h)
    _,_,r=signal.stft(noise.astype(float),fs=SR,nperseg=n,noverlap=n-h)
    ps=np.mean(np.abs(r[:,2:-2])**2,axis=1,keepdims=True)
    # Time-smoothed periodogram; residual floor limits musical-noise suppression.
    power=ndimage.uniform_filter1d(np.abs(z)**2, size=5, axis=1, mode='nearest')
    gain=np.clip(1-strength*ps/np.maximum(power,1e-20),.15,1.)
    _,y=signal.istft(z*gain,fs=SR,nperseg=n,noverlap=n-h)
    return finish(x,y[:len(x)])

def declip_project(x, ceiling=.8, cutoff=4000., iterations=40):
    """Bandlimited alternating projection; retain all unmasked samples exactly.
    Clipped input must be known to have been clipped at caller ceiling.
    """
    x=audio(x); ceiling=scalar(ceiling,.2,.95); cutoff=scalar(cutoff,500,6000)
    if type(iterations) is not int or not 1<=iterations<=80: raise ValueError('iterations')
    if np.max(np.abs(x))>ceiling+2e-6: return Result(x.copy(),'ABSTAIN','CEILING_MISMATCH')
    mask=np.abs(x)>=ceiling-2e-6
    if not mask.any(): return Result(x.copy(),'IDENTITY','NO_MASK')
    if mask.mean()>.3 or max(b-a for a,b in regions(mask))>128: return Result(x.copy(),'ABSTAIN','MASK_SUPPORT')
    y=x.astype(float); s=np.sign(y[mask]); keep=fft.rfftfreq(len(y),1/SR)<=cutoff
    for _ in range(iterations):
        low=fft.irfft(fft.rfft(y)*keep,n=len(y))
        y[mask]=s*np.maximum(s*low[mask],ceiling)
    return finish(x,y)

def declick_ar(x, spans, order=16):
    """Explicit short missing spans; bidirectional regularized AR prediction.
    Refuse rather than use an unreliable context or overwrite outside spans.
    """
    x=audio(x)
    if type(order) is not int or not 4<=order<=32: raise ValueError('order')
    if not isinstance(spans,(list,tuple)) or len(spans)>32: raise ValueError('spans')
    prev=0
    for a,b in spans:
        if type(a) is not int or type(b) is not int or a<512 or b>len(x)-512 or not 1<=b-a<=64 or a-prev<512: raise ValueError('span support')
        prev=b
    if not spans: return Result(x.copy(),'IDENTITY','NO_SPANS')
    def predict(ctx,n):
        v=np.lib.stride_tricks.sliding_window_view(ctx,order+1)
        A=v[:,:-1]; z=v[:,-1]; g=A.T@A
        if np.mean(ctx*ctx)<1e-8: return None
        w=np.linalg.solve(g+np.eye(order)*max(np.trace(g)/order*1e-6,1e-12),A.T@z)
        if np.sqrt(np.mean((A@w-z)**2)/np.mean(z*z))>.35: return None
        h=ctx.tolist()
        for _ in range(n): h.append(float(np.dot(h[-order:],w)))
        return np.asarray(h[-n:])
    y=x.astype(float)
    for a,b in spans:
        left=predict(x[a-512:a].astype(float),b-a); right=predict(x[b:b+512][::-1].astype(float),b-a)
        if left is None or right is None: return Result(x.copy(),'ABSTAIN','UNPREDICTABLE_CONTEXT')
        w=np.linspace(0,1,b-a+2)[1:-1]; y[a:b]=(1-w)*left+w*right[::-1]
    return finish(x,y)

def spectral_inpaint(x, start_bin, end_bin, start_frame, end_frame):
    """Local STFT correction; explicit rectangle, stationary phase proxy.
    Only affected frames and two boundary frames are transformed. Exact
    outside-support PCM copy; no guarantee of nonmasked STFT consistency.
    """
    x=audio(x); n=1024; h=256; nf=(len(x)+h-1)//h+1
    if not all(type(v) is int for v in (start_bin,end_bin,start_frame,end_frame)) or not 1<=start_bin<end_bin<=512 or end_bin-start_bin>32 or not 2<=start_frame<end_frame<nf-1 or end_frame-start_frame>32: raise ValueError('rectangle support')
    win=signal.windows.hann(n,sym=False); scale=win.sum()
    first=(start_frame-1)*h-n//2; last=end_frame*h+n//2
    xp=np.pad(x[max(first,0):min(last,len(x))].astype(float),(max(-first,0),max(last-len(x),0)))
    frames=np.lib.stride_tricks.sliding_window_view(xp,n)[::h]
    z=fft.rfft(frames*win,axis=1)/scale
    bins=np.arange(start_bin,end_bin); a=z[0,bins]; b=z[-1,bins]; span=end_frame-start_frame+1
    advance=2*np.pi*h*bins/n; residual=np.angle(b*np.conj(a)*np.exp(-1j*advance*span))
    if np.max(np.abs(a))+np.max(np.abs(b))<1e-8: return Result(x.copy(),'ABSTAIN','NO_BOUNDARY_ENERGY')
    delta=np.zeros_like(z[1:-1]); k=np.arange(1,span)[:,None]; w=k/span
    mag=(1-w)*np.abs(a)+w*np.abs(b)
    delta[:,bins]=mag*np.exp(1j*(np.angle(a)+advance*k+w*residual))-z[1:-1,bins]
    patches=fft.irfft(delta,n=n,axis=1)*scale*win
    lo=start_frame*h-n//2; hi=(end_frame-1)*h+n//2
    correction=np.zeros(hi-lo); norm=np.zeros_like(correction)
    for i,patch in enumerate(patches): correction[i*h:i*h+n]+=patch
    for j in range(max(0,start_frame-3),min(nf,end_frame+3)):
        a0=j*h-n//2-lo; u=max(a0,0); v=min(a0+n,len(norm))
        if v>u: norm[u:v]+=win[u-a0:v-a0]**2
    u=max(0,lo); v=min(len(x),hi); sl=slice(u-lo,v-lo)
    y=x.astype(float); y[u:v]+=correction[sl]/norm[sl]
    return finish(x,y)
