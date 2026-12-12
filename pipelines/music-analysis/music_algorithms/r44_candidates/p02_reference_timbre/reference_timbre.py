"""Stationary, reference-conditioned harmonic-envelope correction (48 kHz).
Not a voice conversion model, source separation system, or registered ACU.
"""
from dataclasses import dataclass
import numpy as np
from scipy import fft, signal

SR = 48000

@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str


def _audio(x):
    if (not isinstance(x, np.ndarray) or x.dtype != np.float32 or x.ndim != 1
            or not 24000 <= len(x) <= 480000 or not np.isfinite(x).all()
            or np.max(np.abs(x)) > 1):
        raise ValueError('finite normalized mono float32 0.5–10s at 48k required')
    return x


def _f0(v):
    if isinstance(v, (bool, np.bool_)) or not isinstance(v, (float,int,np.floating,np.integer)) or not np.isfinite(v) or not 80 <= v <= 300:
        raise ValueError('explicit F0 must be within 80–300 Hz')
    return float(v)


def _profile(x, f0):
    z = x.astype(np.float64)
    if np.sqrt(np.mean(z*z)) < 1e-4:
        return None
    lag = round(SR/f0)
    a,b = z[:-lag],z[lag:]
    if np.dot(a,b)/(np.linalg.norm(a)*np.linalg.norm(b)+1e-30) < .75:
        return None
    # Fixed centered Hann spectra on overlapping 0.341s windows. Median in
    # amplitude dB is robust to a small number of atypical windows, not a
    # guarantee that the span represents one vowel or stable phoneme.
    n=16384; nfft=65536; win=signal.windows.hann(n, sym=False)
    frames=np.lib.stride_tricks.sliding_window_view(z,n)[::n//2]
    hz=np.arange(np.ceil(200/f0),np.floor(6000/f0)+1)*f0
    bins=hz*nfft/SR
    l=bins.astype(int); frac=bins-l
    # Retain only harmonic bins after each small FFT batch.
    vals=np.empty((len(frames),len(hz)))
    for start in range(0,len(frames),4):
        mag=np.abs(fft.rfft(frames[start:start+4]*win,n=nfft,axis=1))*2/win.sum()
        vals[start:start+4]=mag[:,l]*(1-frac)+mag[:,l+1]*frac
    db=20*np.log10(np.maximum(vals,1e-12))
    median=np.median(db,axis=0)
    # Unsupported harmonics cannot be reconstructed via a gain-only filter.
    if np.min(median) < np.max(median)-50:
        return None
    return hz, median


def render(x, reference, f0_hz, reference_f0_hz):
    """Match relative harmonic-envelope shape, not absolute level.
    Caller supplies independent reference and nominal F0s. No inference of
    singer identity, reference rights, or phoneme equality. Source exact copy
    on abstention; reference is never mixed into source. Offline noncausal.
    """
    x=_audio(x); reference=_audio(reference); f0_hz=_f0(f0_hz); reference_f0_hz=_f0(reference_f0_hz)
    src=_profile(x,f0_hz); ref=_profile(reference,reference_f0_hz)
    if src is None or ref is None:
        return Result(x.copy(),'ABSTAIN','UNSUPPORTED_HARMONIC_PROFILE')
    sf,sd=src; rf,rd=ref
    common=(sf>=max(300,rf[0])) & (sf<=min(5000,rf[-1]))
    if common.sum()<6:
        return Result(x.copy(),'ABSTAIN','INSUFFICIENT_COMMON_SUPPORT')
    hz=sf[common]; delta=np.interp(hz,rf,rd)-sd[common]
    delta-=np.mean(delta)
    if np.max(np.abs(delta))<=.05:
        return Result(x.copy(),'IDENTITY','RELATIVE_ENVELOPE_MATCH')
    gain=np.clip(delta,-9,9)
    # Fade correction outside the shared harmonic span; no extrapolated gain.
    anchors=np.r_[max(0,hz[0]-f0_hz),hz,hz[-1]+f0_hz]
    db=np.r_[0,gain,0]
    pad=4096
    z=np.pad(x.astype(np.float64),pad,mode='reflect')
    freq=fft.rfftfreq(len(z),1/SR)
    y=fft.irfft(fft.rfft(z)*10**(np.interp(freq,anchors,db,left=0,right=0)/20),n=len(z))[pad:pad+len(x)]
    fade=960; w=.5-.5*np.cos(np.linspace(0,np.pi,fade))
    y[:fade]=x[:fade]*(1-w)+y[:fade]*w; y[-fade:]=x[-fade:]*w+y[-fade:]*(1-w)
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:
        return Result(x.copy(),'ABSTAIN','OUTPUT_RANGE')
    return Result(y.astype(np.float32),'RENDERED','OK')
