"""Bounded offline research candidates; no ACU registration or execution authority."""
from dataclasses import dataclass
import numpy as np
from scipy import signal, fft

SR = 48000

@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str


def _audio(x):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 12000<=len(x)<=480000:
        raise ValueError('mono float32, 0.25–10 seconds at 48k required')
    if not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError('normalized finite PCM required')
    return x


def _scalar(v,lo,hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi:
        raise ValueError('parameter outside supported bounds')
    return float(v)


def _finish(x,y):
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:
        return Result(x.copy(),'ABSTAIN','OUTPUT_RANGE')
    return Result(y.astype(np.float32),'RENDERED','OK')


def cepstral_formant(x, ratio, f0_hz):
    """Stationary voiced-span envelope warp; explicit caller F0, no inference.
    Real-cepstral low-quefrency lifter, phase-preserving FFT gain. Whole-span
    circular-domain processing with reflect padding and endpoint crossfade.
    Global envelope only: no individual formant/phoneme protection promise.
    """
    x=_audio(x); ratio=_scalar(ratio,.85,1.15); f0_hz=_scalar(f0_hz,80,300)
    if ratio==1: return Result(x.copy(),'IDENTITY','NEUTRAL')
    if np.sqrt(np.mean(x.astype(np.float64)**2))<1e-4: return Result(x.copy(),'ABSTAIN','LOW_ENERGY')
    # A narrow source-only periodicity witness, not a voicing classifier.
    lag=int(round(SR/f0_hz)); a=x[:-lag].astype(np.float64); b=x[lag:].astype(np.float64)
    periodicity=float(a@b/(np.linalg.norm(a)*np.linalg.norm(b)+1e-30))
    if periodicity<.75: return Result(x.copy(),'ABSTAIN','LOW_PERIODICITY')
    win=4096; hop=2048
    _,px=signal.welch(x.astype(np.float64),fs=SR,nperseg=win,noverlap=win-hop,window='hann',detrend=False,scaling='spectrum')
    logmag=.5*np.log(np.maximum(px,np.max(px)*1e-9))
    cep=fft.irfft(logmag,n=win)
    q=int(round(.45*SR/f0_hz)); taper=np.zeros(win); taper[:q+1]=.5*(1+np.cos(np.pi*np.arange(q+1)/q)); taper[-q:]=taper[1:q+1][::-1]
    env=fft.rfft(cep*taper).real
    f=fft.rfftfreq(win,1/SR); gain=np.interp(f/ratio,f,env)-env
    # Remove overall boost drift using a fixed reference, bound EQ action.
    gain=np.clip(gain,-np.log(10)*9/20,np.log(10)*9/20)
    # No action above 9k, smoothly fade from 6k.
    gain*=np.clip((9000-f)/3000,0,1)
    pad=4096; xp=np.pad(x.astype(np.float64),pad,mode='reflect'); freq=fft.rfftfreq(len(xp),1/SR)
    y=fft.irfft(fft.rfft(xp)*np.exp(np.interp(freq,f,gain)),n=len(xp))[pad:pad+len(x)]
    fade=480; w=.5-.5*np.cos(np.linspace(0,np.pi,fade)); y[:fade]=x[:fade]*(1-w)+y[:fade]*w; y[-fade:]=x[-fade:]*w+y[-fade:]*(1-w)
    return _finish(x,y)


def phase_vocoder(x, stretch):
    """Uniform offline time stretch with fixed 2048/256 STFT geometry.
    Not transient-aware; phase accumulator preserves steady partial frequencies.
    Output is rounded input length * stretch, not resampling of the waveform.
    """
    x=_audio(x); stretch=_scalar(stretch,.8,1.25)
    if stretch==1: return Result(x.copy(),'IDENTITY','NEUTRAL')
    if not np.any(x): return Result(np.zeros(round(len(x)*stretch),np.float32),'RENDERED','SILENCE')
    nfft=2048; hop=256; nout=round(len(x)*stretch)
    # Centered analysis; padded enough for all fractional interpolation frames.
    xp=np.pad(x.astype(np.float64),(nfft//2,nfft*2),mode='constant'); win=signal.windows.hann(nfft,sym=False)
    frames=np.lib.stride_tricks.sliding_window_view(xp,nfft)[::hop]
    spec=fft.rfft(frames*win,axis=1)
    advance=2*np.pi*hop*np.arange(spec.shape[1])/nfft
    steps=np.arange(0,(nout+nfft//2)/hop+1)/stretch
    phase=np.angle(spec[0]); out=np.zeros((len(steps)-1)*hop+nfft); norm=np.zeros_like(out)
    for j,t in enumerate(steps):
        i=int(t); frac=t-i
        if i+1>=len(spec): return Result(x.copy(),'ABSTAIN','ANALYSIS_SUPPORT')
        a,b=spec[i],spec[i+1]; mag=(1-frac)*np.abs(a)+frac*np.abs(b)
        frame=fft.irfft(mag*np.exp(1j*phase),nfft)*win
        k=j*hop; out[k:k+nfft]+=frame; norm[k:k+nfft]+=win*win
        delta=np.angle(b)-np.angle(a)-advance
        phase+=advance+np.angle(np.exp(1j*delta))
    start=nfft//2; y=out[start:start+nout]; den=norm[start:start+nout]
    if len(y)!=nout or np.min(den)<1e-8: return Result(x.copy(),'ABSTAIN','SYNTHESIS_SUPPORT')
    return _finish(x,y/den)
