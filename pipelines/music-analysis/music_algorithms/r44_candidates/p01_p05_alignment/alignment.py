"""Offline bounded complementary DSP. Explicit 48 kHz mono float32; not active ACUs."""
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
        raise ValueError('normalized finite mono float32 48k, .25–10s')
    return x

def number(v,lo,hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi: raise ValueError('parameter range')
    return float(v)

def copy(x,reason='NEUTRAL',status='IDENTITY'): return Result(x.copy(),status,reason)
def finish(x,y):
    if len(y)!=len(x) or not np.isfinite(y).all() or np.max(np.abs(y))>1: return copy(x,'OUTPUT_RANGE','ABSTAIN')
    return Result(y.astype(np.float32),'RENDERED','OK')
def edges(x,y,n=480):
    w=.5-.5*np.cos(np.linspace(0,np.pi,n)); y[:n]=x[:n]*(1-w)+y[:n]*w; y[-n:]=x[-n:]*w+y[-n:]*(1-w); return y

def contour_correct(x, target_hz, max_cents=150):
    """Absolute target contour at each input sample; single-component only.
    Analytic phase reconstruction preserves measured envelope, not harmonic voice.
    No score inference. Guard rejects unsupported envelope/IF and excessive shift.
    """
    x=audio(x); max_cents=number(max_cents,1,300)
    if not isinstance(target_hz,np.ndarray) or target_hz.shape!=x.shape or target_hz.dtype.kind!='f' or not np.isfinite(target_hz).all() or np.min(target_hz)<100 or np.max(target_hz)>600: raise ValueError('target geometry/range')
    if np.max(np.abs(np.diff(target_hz.astype(float))))>0.05: raise ValueError('target discontinuity')
    z=x.astype(float); pad=4096; a=signal.hilbert(np.pad(z,pad,mode='reflect'))[pad:pad+len(z)]
    amp=np.abs(a); phase=np.unwrap(np.angle(a)); f=np.diff(phase)*SR/(2*np.pi)
    interior=slice(2400,-2400); ai=amp[interior]; fi=f[interior]
    if np.median(ai)<1e-4 or np.quantile(ai,.01)<.2*np.median(ai) or np.quantile(fi,.01)<80 or np.quantile(fi,.99)>750: return copy(x,'UNSTABLE_COMPONENT','ABSTAIN')
    # Narrow-band witness against arbitrary broadband/noise. Also catches many harmonic stacks, not all.
    power=np.abs(fft.rfft(z*signal.windows.hann(len(z),sym=False)))**2; hz=fft.rfftfreq(len(z),1/SR)
    target=target_hz.astype(float); band=(hz>=target.min()*2**(-max_cents/1200)*.92)&(hz<=target.max()*2**(max_cents/1200)*1.08)
    if power[band].sum()<.985*power.sum(): return copy(x,'NOT_SINGLE_COMPONENT','ABSTAIN')
    desired=(target[:-1]+target[1:])*.5; shift=1200*np.log2(np.maximum(fi,1e-9)/desired[interior]);
    if np.quantile(np.abs(shift),.99)>max_cents: return copy(x,'SHIFT_LIMIT','ABSTAIN')
    # Anchor reconstructed phase to source at fade end; no phase continuity promise at tail.
    p=np.r_[0.,np.cumsum(2*np.pi*desired/SR)]; p+=phase[480]-p[480]
    return finish(x,edges(z,amp*np.cos(p)))

def reference_tilt(x,reference,max_db=6.,strength=1.):
    """Fit only broad spectral tilt (dB/oct), robust to narrow band deviations.
    Uses stationary Welch band powers, no loudness matching or phoneme alignment.
    """
    x=audio(x); reference=audio(reference); max_db=number(max_db,1,12); strength=number(strength,0,1)
    if strength==0 or np.array_equal(x,reference): return copy(x)
    f,p=signal.welch(x.astype(float),SR,nperseg=4096,detrend=False); _,q=signal.welch(reference.astype(float),SR,nperseg=4096,detrend=False)
    centers=250*2**(np.arange(13)/3); vals=[]; positions=[]
    for c in centers:
        m=(f>=c*2**(-1/6))&(f<c*2**(1/6)); a=p[m].sum(); b=q[m].sum()
        if a>p.sum()*1e-5 and b>q.sum()*1e-5: vals.append(10*np.log10(b/a)); positions.append(np.log2(c/1000))
    if len(vals)<10: return copy(x,'INSUFFICIENT_BANDS','ABSTAIN')
    # Median pair slopes, removes uniform level offsets; bound per-frequency gain.
    u=np.array(positions); v=np.array(vals); i,j=np.triu_indices(len(u),1); slope=np.median((v[j]-v[i])/(u[j]-u[i]))
    if abs(slope)*strength<.01: return copy(x,'NEGLIGIBLE_TILT')
    z=x.astype(float); xp=np.pad(z,4096,mode='reflect'); hz=fft.rfftfreq(len(xp),1/SR)
    db=np.clip(slope*strength*np.log2(np.clip(hz,250,4000)/1000),-max_db,max_db)
    y=fft.irfft(fft.rfft(xp)*10**(db/20),len(xp))[4096:4096+len(x)]
    return finish(x,edges(z,y))

def fractional_delay(x,delay_frames):
    """Fixed-duration signed fractional delay, zero extension; integer exact shift.
    129-tap windowed sinc, centered offline, no automatic lag estimation.
    """
    x=audio(x); d=number(delay_frames,-480,480)
    if d==0: return copy(x)
    whole=int(np.floor(d)); frac=d-whole
    if frac:
        k=np.arange(-64,65); h=np.sinc(k-frac)*np.kaiser(129,8.); h/=h.sum()
        # Convolve with margin BEFORE shifting, to retain the nonzero sinc tail.
        z=np.convolve(np.pad(x.astype(float), (544,544)),h,mode='same'); y=z[544-whole:544-whole+len(x)]
    else:
        y=np.zeros_like(x)
        if whole>0: y[whole:]=x[:-whole]
        else: y[:whole]=x[-whole:]
    return finish(x,y)

def sidechain_compress(x,threshold_db=-18,ratio=4,highpass_hz=150,attack_ms=10,release_ms=100):
    """Feedforward RMS envelope of high-passed detector only, broadband gain.
    Highpass does not filter output audio. Zero-state offline, not limiter.
    """
    x=audio(x); th=number(threshold_db,-60,0); ratio=number(ratio,1,20); hp=number(highpass_hz,0,1000); at=number(attack_ms,1,100); rel=number(release_ms,10,1000)
    if ratio==1: return copy(x)
    z=x.astype(float); detector=signal.sosfilt(signal.butter(2,hp,fs=SR,btype='highpass',output='sos'),z) if hp else z
    a=np.exp(-1/(.01*SR)); power=signal.lfilter([1-a],[1,-a],detector*detector)
    desired=-np.maximum(10*np.log10(np.maximum(power,1e-20))-th,0)*(1-1/ratio)
    if not np.any(desired): return copy(x)
    a=np.exp(-1/(at*.001*SR)); r=np.exp(-1/(rel*.001*SR)); g=np.empty(len(z)); prev=0.
    for i,v in enumerate(desired):
        c=a if v<prev else r; prev=c*prev+(1-c)*v; g[i]=prev
    return finish(x,z*10**(g/20))

def harmonic_hum(x,base_hz=50,harmonics=6,max_cut_db=24):
    """Known-frequency stationary sinusoidal subtraction. No automatic hum detection.
    Bounded harmonic projection using a Gram solve, no adjacent bin notch.
    Legitimate signal at the same frequencies is indistinguishable from hum.
    """
    x=audio(x); f=number(base_hz,45,65); cap=number(max_cut_db,0,30)
    if type(harmonics) is not int or not 1<=harmonics<=12: raise ValueError('harmonics')
    if cap==0: return copy(x)
    z=x.astype(float); freqs=f*np.arange(1,harmonics+1); k=2*harmonics; gram=np.zeros((k,k)); rhs=np.zeros(k)
    def design(start,end):
        phi=(2*np.pi/SR)*np.arange(start,end)[:,None]*freqs
        return np.concatenate((np.cos(phi),np.sin(phi)),axis=1)
    for a in range(0,len(z),8192):
        b=min(a+8192,len(z)); A=design(a,b); gram+=A.T@A; rhs+=A.T@z[a:b]
    w=np.linalg.solve(gram,rhs); y=z.copy(); factor=1-10**(-cap/20)
    for a in range(0,len(z),8192):
        b=min(a+8192,len(z)); y[a:b]-=factor*(design(a,b)@w)
    return finish(x,y)
