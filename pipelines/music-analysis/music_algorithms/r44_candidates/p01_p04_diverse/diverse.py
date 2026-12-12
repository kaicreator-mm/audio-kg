"""Five bounded offline DSP candidates. Not active ACUs; 48 kHz mono only."""
from dataclasses import dataclass
import numpy as np
from scipy import signal, fft, linalg

SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str

def audio(x):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 24000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError('normalized mono float32 0.5–10s at 48k required')
    return x

def scalar(v,lo,hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi: raise ValueError('parameter bounds')
    return float(v)

def copy(x,reason,status='ABSTAIN'): return Result(x.copy(),status,reason)
def finish(x,y,n=None):
    if len(y)!=(len(x) if n is None else n) or not np.isfinite(y).all() or np.max(np.abs(y))>1: return copy(x,'OUTPUT_RANGE_OR_GEOMETRY')
    return Result(y.astype(np.float32),'RENDERED','OK')
def fade(x,y):
    w=.5-.5*np.cos(np.linspace(0,np.pi,960)); y[:960]=x[:960]*(1-w)+y[:960]*w; y[-960:]=x[-960:]*w+y[-960:]*(1-w); return y

def harmonic_expression(x,f0_hz,depth_cents,rate_hz,harmonics=4):
    """Coherent harmonic demodulation with shared fundamental phase modulation.
    Stationary explicit F0 only; residual-energy refusal, no inferred vibrato removal.
    """
    x=audio(x); f=scalar(f0_hz,100,300); d=scalar(depth_cents,-30,30); r=scalar(rate_hz,3,7)
    if type(harmonics)!=int or not 1<=harmonics<=8: raise ValueError('harmonics 1–8')
    if d==0:return copy(x,'NEUTRAL','IDENTITY')
    if len(x)<SR:return copy(x,'SHORT_SPAN')
    z=x.astype(float); t=np.arange(len(x))/SR; phase=2*np.pi*f*t
    delta=np.r_[0.,np.cumsum(2*np.pi*f*(np.exp2(d*np.sin(2*np.pi*r*t[:-1])/1200)-1)/SR)]
    sos=signal.butter(4,.30*f,fs=SR,output='sos'); rec=np.zeros_like(z); changed=np.zeros_like(z)
    for k in range(1,harmonics+1):
        carrier=np.exp(1j*k*phase); env=signal.sosfiltfilt(sos,z*carrier.conj()); a=2*env*carrier
        rec+=a.real; changed+=(a*np.exp(1j*k*delta)).real
    core=slice(2400,-2400); energy=np.linalg.norm(z[core]); residual=np.linalg.norm((z-rec)[core])
    if energy<1e-3 or residual/energy>.15:return copy(x,'UNSUPPORTED_HARMONIC_RESIDUAL')
    return finish(x,fade(x,z-rec+changed))

def lpc_formant_warp(x,f0_hz,ratio,order=24):
    """All-pole envelope frequency warp; source-only LPC ratio, zero-phase EQ.
    Distinct from cepstral smoothing; no individual formant target guarantee.
    """
    x=audio(x); f0=scalar(f0_hz,80,300); ratio=scalar(ratio,.9,1.1)
    if type(order)!=int or order not in (16,24,32):raise ValueError('order')
    if ratio==1:return copy(x,'NEUTRAL','IDENTITY')
    z=x.astype(float); lag=round(SR/f0); a,b=z[:-lag],z[lag:]; energy=np.dot(z,z)
    if energy/len(z)<1e-8 or np.dot(a,b)/(np.linalg.norm(a)*np.linalg.norm(b)+1e-30)<.8:return copy(x,'LOW_PERIODICITY')
    # Pre-emphasis then autocorrelation LPC with diagonal regularization.
    u=signal.lfilter([1,-.95],[1],z); ac=np.array([np.dot(u[:len(u)-k],u[k:]) for k in range(order+1)])
    if ac[0]<1e-8:return copy(x,'LOW_ENERGY')
    try: coeff=np.r_[1.,linalg.solve_toeplitz(ac[:order]+np.r_[ac[0]*1e-4,np.zeros(order-1)],-ac[1:])]
    except (ValueError,linalg.LinAlgError):return copy(x,'LPC_SOLVE')
    if np.max(np.abs(np.roots(coeff)))>=1:return copy(x,'UNSTABLE_LPC')
    hz=np.linspace(0,SR/2,8193); _,h=signal.freqz([1],coeff,worN=hz,fs=SR); env=20*np.log10(np.maximum(abs(h),1e-12)); gain=np.interp(hz/ratio,hz,env)-env
    gain=np.clip(gain,-9,9)*np.clip((8000-hz)/2000,0,1)
    p=4096; u=np.pad(z,p,mode='reflect'); y=fft.irfft(fft.rfft(u)*10**(np.interp(fft.rfftfreq(len(u),1/SR),hz,gain)/20),n=len(u))[p:p+len(z)]
    return finish(x,fade(x,y))

def locked_phase_vocoder(x,stretch):
    """Identity phase locking to nearest local spectral peak; 2048/256 STFT."""
    x=audio(x); stretch=scalar(stretch,.8,1.25)
    if stretch==1:return copy(x,'NEUTRAL','IDENTITY')
    n=2048; hop=256; nout=round(len(x)*stretch); win=signal.windows.hann(n,sym=False)
    xp=np.pad(x.astype(float),(n//2,n*2)); sp=fft.rfft(np.lib.stride_tricks.sliding_window_view(xp,n)[::hop]*win,axis=1)
    adv=2*np.pi*hop*np.arange(sp.shape[1])/n; steps=np.arange(0,(nout+n//2)/hop+1)/stretch
    out=np.zeros((len(steps)-1)*hop+n); norm=np.zeros_like(out); phase=np.angle(sp[0]); bins=np.arange(len(phase))
    for j,t in enumerate(steps):
        i=int(t); q=t-i
        if i+1>=len(sp):return copy(x,'ANALYSIS_SUPPORT')
        a,b=sp[i],sp[i+1]; aa=np.angle(a); mag=(1-q)*abs(a)+q*abs(b)
        peaks=signal.find_peaks(mag)[0]; peaks=peaks[mag[peaks]>=max(mag.max()*1e-3,1e-12)]
        if len(peaks):
            # Searchsorted nearest peak, O(B log P), not B×P distance matrix.
            right=np.clip(np.searchsorted(peaks,bins),0,len(peaks)-1); left=np.maximum(right-1,0); near=peaks[np.where(abs(bins-peaks[left])<=abs(bins-peaks[right]),left,right)]
            phase=phase[near]+aa-aa[near]
        frame=fft.irfft(mag*np.exp(1j*phase),n=n)*win; k=j*hop; out[k:k+n]+=frame; norm[k:k+n]+=win*win
        phase=(phase+adv+(np.angle(b)-aa-adv+np.pi)%(2*np.pi)-np.pi+np.pi)%(2*np.pi)-np.pi
    sl=slice(n//2,n//2+nout)
    if len(out[sl])!=nout or np.min(norm[sl])<1e-8:return copy(x,'SYNTHESIS_SUPPORT')
    return finish(x,out[sl]/norm[sl],nout)

def minimum_phase_design(hz,q,gain_db):
    hz=scalar(hz,250,12000); q=scalar(q,.4,4); g=scalar(gain_db,-12,12)
    n=32768; w=2*np.pi*np.arange(n//2+1)/n; z=np.exp(-1j*w); A=10**(g/40); alpha=np.sin(2*np.pi*hz/SR)/(2*q); c=-2*np.cos(2*np.pi*hz/SR)
    target=abs((1+alpha*A+c*z+(1-alpha*A)*z*z)/(1+alpha/A+c*z+(1-alpha/A)*z*z))
    cep=fft.irfft(np.log(target),n=n); causal=np.zeros(n); causal[0]=cep[0]; causal[1:n//2]=2*cep[1:n//2]; causal[n//2]=cep[n//2]
    h=fft.irfft(np.exp(fft.rfft(causal)),n=n)[:2049]; measured=abs(fft.rfft(h,n=n)); error=float(np.max(abs(20*np.log10(np.maximum(measured,1e-12)/target))))
    return h,error

def minimum_phase_eq(x,hz,q,gain_db):
    """Causal zero-state 2049-tap minimum-phase approximation to RBJ magnitude."""
    x=audio(x); g=scalar(gain_db,-12,12); h,err=minimum_phase_design(hz,q,g)
    if g==0:return copy(x,'NEUTRAL','IDENTITY')
    if err>.5:return copy(x,'RESPONSE_MISMATCH')
    return finish(x,signal.oaconvolve(x.astype(float),h)[:len(x)])

def causal_dynamic_eq(x,center_hz,width_oct,threshold_db,ratio,max_cut_db=12):
    """Causal Butterworth bandpass subtraction; RMS one-pole detector.
    Not a minimum-phase peaking response: phase interaction can alter adjacent bands.
    """
    x=audio(x); f=scalar(center_hz,500,8000); w=scalar(width_oct,.5,2); th=scalar(threshold_db,-60,-6); r=scalar(ratio,1,10); cap=scalar(max_cut_db,0,18)
    if r==1 or cap==0:return copy(x,'NEUTRAL','IDENTITY')
    z=x.astype(float); sos=signal.butter(2,[f*2**(-w/2),f*2**(w/2)],btype='bandpass',fs=SR,output='sos'); band=signal.sosfilt(sos,z)
    a=np.exp(-1/(.02*SR)); power=signal.lfilter([1-a],[1,-a],band*band); level=10*np.log10(np.maximum(power,1e-30)); cut=np.minimum(cap,np.maximum(level-th,0)*(1-1/r)); b=np.exp(-1/(.03*SR)); cut=signal.lfilter([1-b],[1,-b],cut)
    if not np.any(cut):return copy(x,'BELOW_THRESHOLD','IDENTITY')
    return finish(x,z+(10**(-cut/20)-1)*band)
