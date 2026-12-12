"""Source-free offline spectral dynamic EQ candidate, not an active ACU."""
from dataclasses import dataclass
import math
import numpy as np
from scipy import fft

RATE = 48000
NFFT = 2048
HOP = 256
WINDOW = np.hanning(NFFT).astype(np.float64)
FREQ = fft.rfftfreq(NFFT, 1 / RATE)
WEIGHTS = np.full(FREQ.size, 2.0); WEIGHTS[[0,-1]] = 1.0
MAX_FRAMES = RATE * 10

@dataclass(frozen=True)
class Settings:
    center_hz: float = 3000
    width_oct: float = 1.0
    threshold_db: float = -24
    ratio: float = 3
    max_cut_db: float = 12
    attack_ms: float = 15
    release_ms: float = 100


def _validate(x, p, rate):
    if type(rate) is not int or rate != RATE or not isinstance(x, np.ndarray) or x.dtype != np.float32 or x.ndim != 1 or not NFFT <= len(x) <= MAX_FRAMES:
        raise ValueError('expected 48 kHz mono float32, 2048..480000 frames')
    if not np.isfinite(x).all() or np.max(np.abs(x)) > 1:
        raise ValueError('invalid PCM')
    if not isinstance(p, Settings): raise ValueError('Settings required')
    for name, lo, hi in [('center_hz',500,10000),('width_oct',.5,2),('threshold_db',-60,-6),('ratio',1,10),('max_cut_db',0,18),('attack_ms',5,100),('release_ms',20,500)]:
        v = getattr(p,name)
        if isinstance(v,(bool,np.bool_)) or not isinstance(v,(float,int,np.floating,np.integer)) or not math.isfinite(v) or not lo <= v <= hi:
            raise ValueError('out of range: '+name)


def band_mask(p):
    """Flat central region and raised-cosine skirts in log frequency."""
    d = np.abs(np.log2(np.maximum(FREQ,1)/p.center_hz)) / (p.width_oct/2)
    return np.where(d<=.5,1.,np.where(d<1,.5*(1+np.cos(np.pi*(2*d-1))),0.))


def render(x, settings=Settings(), rate=RATE):
    return _render(x, settings, rate, 64)


def _render(x, settings, rate, block_frames):
    """Return (PCM, diagnostic). Centered WOLA; attenuation-only spectral gains.

    Noncausal offline processor; no true-peak, phonetic or natural quality claim.
    Input never modified; identity and range abstention are exact copies.
    """
    _validate(x,settings,rate)
    p = settings
    def receipt(status, **kw):
        return dict(status=status, frames=len(x), quality='NOT_ASSESSED', execution_authority=False, **kw)
    if p.ratio==1 or p.max_cut_db==0:
        return x.copy(),receipt('IDENTITY',max_cut_db=0.)
    mask=band_mask(p)
    pad=NFFT//2
    total=(math.ceil(len(x)/HOP)*HOP)+NFFT
    z=np.pad(x.astype(np.float64),(pad,total-len(x)-pad),mode='reflect')
    frames=np.lib.stride_tricks.sliding_window_view(z,NFFT)[::HOP]
    out=np.zeros(len(z)); norm=np.zeros(len(z)); cuts=[]; state=0.
    a=math.exp(-HOP/(RATE*p.attack_ms/1000)); r=math.exp(-HOP/(RATE*p.release_ms/1000))
    cal=NFFT*np.dot(WINDOW,WINDOW)
    # Fixed blocks bound complex spectra memory; state continues across blocks.
    w2=WINDOW**2
    for b in range(0,len(frames),block_frames):
        X=fft.rfft(frames[b:b+block_frames]*WINDOW,axis=1)
        power=np.sum((X.real**2+X.imag**2)*(WEIGHTS*mask),axis=1)/cal
        levels=10*np.log10(np.maximum(power,1e-30))
        targets=np.minimum(p.max_cut_db,np.maximum(0.,levels-p.threshold_db)*(1-1/p.ratio))
        block=[]
        for t in targets:
            c=a if t>state else r
            state=c*state+(1-c)*float(t); block.append(state)
        cuts.extend(block)
        Y=fft.irfft(X*10**(-np.asarray(block)[:,None]*mask[None,:]/20),n=NFFT,axis=1)*WINDOW
        for j,y in enumerate(Y):
            s=(b+j)*HOP; out[s:s+NFFT]+=y; norm[s:s+NFFT]+=w2
    if max(cuts)==0:
        return x.copy(),receipt('IDENTITY',max_cut_db=0.)
    sl=slice(pad,pad+len(x))
    if np.min(norm[sl])<=1e-10: raise RuntimeError('WOLA coverage failure')
    y=out[sl]/norm[sl]
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:
        return x.copy(),receipt('ABSTAIN_RANGE',max_cut_db=float(max(cuts)))
    return y.astype(np.float32),receipt('RENDERED',max_cut_db=float(max(cuts)),context_frames=pad,hop_frames=HOP)
