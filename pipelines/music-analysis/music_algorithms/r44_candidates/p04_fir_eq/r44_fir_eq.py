"""Offline P04 FIR parametric EQ candidate; no registry or execution authority."""
from dataclasses import dataclass
import math
import numpy as np
from scipy.signal import firwin2, fftconvolve

RATE = 48000
MAX_FRAMES = RATE * 60
MAX_BANDS = 4
TAPS = 4097
GRID = 16385

@dataclass(frozen=True)
class Band:
    hz: float
    q: float
    gain_db: float

def _bands(bands):
    if not isinstance(bands, (tuple, list)) or not 1 <= len(bands) <= MAX_BANDS:
        raise ValueError('one to four explicit bands required')
    for b in bands:
        if type(b) is not Band or any(type(v) not in (int, float) or not math.isfinite(v) for v in (b.hz,b.q,b.gain_db)):
            raise ValueError('finite numeric band parameters required')
        if not (250 <= b.hz <= 12000 and .4 <= b.q <= 4 and -12 <= b.gain_db <= 12):
            raise ValueError('band outside bounded candidate range')
    if sum(max(0,b.gain_db) for b in bands)>18:
        raise ValueError('aggregate boost exceeds 18 dB')
    return tuple(bands)

def _target(bands, hz):
    # RBJ peaking target magnitude; FIR design uses magnitude only, not IIR filtering.
    w = 2*np.pi*np.asarray(hz,dtype=np.float64)/RATE
    z = np.exp(-1j*w)
    target = np.ones_like(w)
    for b in bands:
        A = 10**(b.gain_db/40)
        w0 = 2*np.pi*b.hz/RATE
        alpha = np.sin(w0)/(2*b.q)
        c = -2*np.cos(w0)
        target *= np.abs((1+alpha*A+c*z+(1-alpha*A)*z*z)/(1+alpha/A+c*z+(1-alpha/A)*z*z))
    return target

def design(bands):
    """Return symmetric, fixed-length FIR, reject response mismatch above 0.5 dB."""
    bands=_bands(bands)
    if all(b.gain_db==0 for b in bands):
        h=np.zeros(TAPS); h[TAPS//2]=1
        return h, 0.0
    grid=np.linspace(0,RATE/2,GRID)
    h=firwin2(TAPS,grid,_target(bands,grid),fs=RATE,window=('kaiser',8.0))
    # Enforce exact coefficient symmetry despite floating-point design roundoff.
    h=(h+h[::-1])*0.5
    # Separate half-grid validation; no natural quality claim.
    f=(np.arange(GRID-1)+.5)*(RATE/2)/(GRID-1)
    # Half-grid frequencies are odd bins of a zero-padded FFT.
    response=np.fft.rfft(h,n=4*(GRID-1))[1:-1:2]
    error=float(np.max(np.abs(20*np.log10(np.maximum(abs(response),1e-12)/_target(bands,f)))))
    if not np.isfinite(h).all() or error>.5:
        raise ValueError(f'FIR_RESPONSE_OUT_OF_SCOPE:{error:.6f}dB')
    return h,error

def render(audio,bands,*,rate=RATE):
    """Return (audio, receipt). Explicit offline mono normalized float32; never clip.

    Whole-buffer processing only. Reflection supplies boundary context; first/last
    2048 samples and pre-ringing require special care in real exploratory use.
    Out-of-range results abstain to an exact copy, not automatic normalization.
    """
    if type(rate) is not int or rate != RATE: raise ValueError('48 kHz only')
    if type(audio) is not np.ndarray or audio.dtype != np.float32 or audio.ndim!=1 or not TAPS <= len(audio)<=MAX_FRAMES:
        raise ValueError('bounded mono float32 buffer required')
    if not np.isfinite(audio).all() or np.max(np.abs(audio))>1: raise ValueError('normalized finite audio required')
    bands=_bands(bands)
    receipt={'algorithm':'linear_phase_fir_parametric_eq','state':'BYPASS','reason':'ZERO_GAIN','frames':len(audio),'rate':rate,'quality':'NOT_ASSESSED','execution_authority':False,'context_frames':TAPS//2,'compensated_delay_frames':TAPS//2,'response_error_db':None}
    if all(b.gain_db==0 for b in bands): return audio.copy(),receipt
    try: h,error=design(bands)
    except ValueError as e:
        if not str(e).startswith('FIR_RESPONSE_OUT_OF_SCOPE:'): raise
        return audio.copy(),{**receipt,'state':'ABSTAIN','reason':str(e)}
    n=TAPS//2
    padded=np.pad(audio.astype(np.float64),(n,n),mode='reflect')
    y=fftconvolve(padded,h,mode='valid')
    if len(y)!=len(audio) or not np.isfinite(y).all() or np.max(np.abs(y))>1:
        return audio.copy(),{**receipt,'state':'ABSTAIN','reason':'OUTPUT_RANGE_OR_GEOMETRY','response_error_db':error}
    return y.astype(np.float32),{**receipt,'state':'RENDERED','reason':None,'response_error_db':error}
