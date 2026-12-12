"""Bounded offline DSP candidates. No registry, source access, or execution authority."""
from dataclasses import dataclass
import numpy as np
from scipy import fft, signal, ndimage
SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str

def audio(x):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError('finite normalized mono float32, 48k, .25–10s')
    return x

def scalar(v,lo,hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi: raise ValueError('parameter bounds')
    return float(v)

def copy(x,reason='NEUTRAL',status='IDENTITY'):
    return Result(x.copy(),status,reason)

def finish(x,y):
    if not np.isfinite(y).all() or np.max(np.abs(y))>1: return copy(x,'OUTPUT_RANGE','ABSTAIN')
    return Result(y.astype(np.float32),'RENDERED','OK')

def harmonic_pitch(x,f0,cents,harmonics=12):
    """Explicit stationary F0 sinusoidal fit/resynthesis; not a general vocal renderer."""
    x=audio(x); f0=scalar(f0,80,440); cents=scalar(cents,-300,300)
    if type(harmonics) is not int or not 2<=harmonics<=24: raise ValueError('harmonics')
    if cents==0: return copy(x)
    t=np.arange(len(x),dtype=float)/SR; z=x.astype(float); energy=np.mean(z*z)
    if energy<1e-8: return copy(x,'LOW_ENERGY','ABSTAIN')
    # Exact least-squares fit via normal equations with bounded columns; process blocks.
    freq=f0*np.arange(1,harmonics+1); g=np.zeros((2*harmonics,2*harmonics)); rhs=np.zeros(2*harmonics)
    def design(t,f):
        a=2*np.pi*t[:,None]*f; return np.concatenate((np.cos(a),np.sin(a)),axis=1)
    for i in range(0,len(x),4096):
        A=design(t[i:i+4096],freq); g+=A.T@A; rhs+=A.T@z[i:i+4096]
    w=np.linalg.solve(g,rhs); y=np.empty_like(z); residual=0.
    for i in range(0,len(x),4096):
        sl=slice(i,i+4096); a=design(t[sl],freq)@w; residual+=np.sum((z[sl]-a)**2)
        y[sl]=design(t[sl],freq*2**(cents/1200))@w
    if residual/(len(z)*energy)>.025: return copy(x,'NONSTATIONARY_OR_UNMODELED','ABSTAIN')
    # Endpoint fade; output is not a transient/phase-continuity guarantee.
    fade=480; a=.5-.5*np.cos(np.linspace(0,np.pi,fade)); y[:fade]=z[:fade]*(1-a)+y[:fade]*a; y[-fade:]=z[-fade:]*a+y[-fade:]*(1-a)
    return finish(x,y)

def _stft(x):
    return signal.stft(x.astype(float),fs=SR,nperseg=1024,noverlap=768)[2]
def _istft(z,n):
    return signal.istft(z,fs=SR,nperseg=1024,noverlap=768)[1][:n]

def aligned_timbre(x,reference,max_db=9.,strength=1.):
    """Time-aligned local log-power envelope ratio; reference content must correspond."""
    x=audio(x); reference=audio(reference); max_db=scalar(max_db,1,12); strength=scalar(strength,0,1)
    if len(x)!=len(reference): raise ValueError('aligned geometry')
    if strength==0 or np.array_equal(x,reference): return copy(x)
    a,b=_stft(x),_stft(reference)
    # Smooth in frequency then time; normalize each frame's power to avoid level matching.
    p=ndimage.uniform_filter(np.abs(a)**2,size=(17,5),mode='nearest'); q=ndimage.uniform_filter(np.abs(b)**2,size=(17,5),mode='nearest')
    ep=p.sum(axis=0); eq=q.sum(axis=0); valid=(ep>1e-9)&(eq>1e-9)
    if valid.mean()<.8: return copy(x,'LOW_ALIGNED_SUPPORT','ABSTAIN')
    p=p/np.maximum(ep,1e-20); q=q/np.maximum(eq,1e-20)
    db=np.clip(10*np.log10(np.maximum(q,1e-12)/np.maximum(p,1e-12)),-max_db,max_db)*strength
    db[:,~valid]=0.; y=_istft(a*10**(db/20),len(x)); return finish(x,y)

def redistribute_silence(x,edits):
    """Exact-zero interval insertion/deletion; preserves all nonedited PCM, no time stretch of voiced regions."""
    x=audio(x)
    if not isinstance(edits,(list,tuple)) or len(edits)>32: raise ValueError('edits')
    prev=0; chunks=[]; total=len(x); changed=False
    for a,b,n in edits:
        if not all(type(v) is int for v in (a,b,n)) or not prev<=a<b<=len(x) or b-a<240 or not 0<=n<=2*SR: raise ValueError('edit geometry')
        if np.any(x[a:b]): return copy(x,'NONZERO_SUPPORT','ABSTAIN')
        chunks.extend((x[prev:a],np.zeros(n,np.float32))); prev=b; total+=n-(b-a); changed|=n!=b-a
    if not .8*len(x)<=total<=1.25*len(x): return copy(x,'DURATION_RANGE','ABSTAIN')
    if not changed: return copy(x)
    chunks.append(x[prev:]); return Result(np.concatenate(chunks),'RENDERED','OK')

def uniform_peak_cap(x,ceiling_db=-1.):
    """Whole-file scalar headroom control, not a dynamic limiter or certified true peak meter."""
    x=audio(x); ceiling_db=scalar(ceiling_db,-12,-.1); cap=10**(ceiling_db/20)
    def meter(v,f,beta): return float(np.max(np.abs(signal.resample_poly(v.astype(float),f,1,window=('kaiser',beta)))))
    p=meter(x,8,8); check=meter(x,16,12)
    if max(p,check)<=cap: return copy(x)
    # Headroom below both finite interpolation grids; avoid a local gain envelope.
    gain=cap/max(p,check)*.999; y=(x.astype(float)*gain).astype(np.float32)
    if meter(y,16,12)>cap or np.max(np.abs(y))>cap: return copy(x,'METER_GUARD','ABSTAIN')
    return finish(x,y)

def decision_wiener(x,noise,alpha=.96,floor=.12):
    """Decision-directed a priori SNR Wiener gain with stationary noise reference."""
    x=audio(x); noise=audio(noise); alpha=scalar(alpha,.8,.99); floor=scalar(floor,.05,.5)
    if not np.any(noise): return copy(x)
    z=_stft(x); n=_stft(noise); ps=np.mean(np.abs(n[:,2:-2])**2,axis=1)
    ps=np.maximum(ps,max(float(np.max(ps))*1e-8,1e-20)); gamma=np.abs(z)**2/ps[:,None]
    gains=np.empty_like(gamma); previous=np.maximum(gamma[:,0]-1,0.)
    for k in range(gamma.shape[1]):
        xi=alpha*previous+(1-alpha)*np.maximum(gamma[:,k]-1,0.)
        g=np.clip(xi/(1+xi),floor,1.); gains[:,k]=g; previous=g*g*gamma[:,k]
    return finish(x,_istft(z*gains,len(x)))
