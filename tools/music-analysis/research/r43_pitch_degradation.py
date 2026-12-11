"""Exact-clock controlled pitch degradation candidate, not restoration or truth."""
import hashlib
import importlib.metadata
import math
import numpy as np
from scipy.signal import resample

RATE = 48000
FFT = 2048
HOP = 256
STRATA = (-200, -100, -50, 0, 50, 100, 200)


def _sha(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def degrade(pcm, cents):
    """Time-stretch, then Fourier-resample to the original number of frames.

    Whole admitted clip only. No natural phoneme alignment or formant truth
    inferred. Periodic Fourier boundary behavior and phase-vocoder transients
    require separate protection checks before use on recorded material.
    """
    if (type(pcm) is not np.ndarray or pcm.dtype != np.dtype('<f4') or pcm.ndim != 1
            or not 18000 <= len(pcm) <= 144000 or not np.isfinite(pcm).all()
            or np.any(abs(pcm)>1)):
        raise ValueError('bounded normalized mono48k clip')
    if type(cents) is not int or cents not in STRATA:
        raise ValueError('explicit frozen pitch stratum')
    n = len(pcm)
    common = dict(input_sha256=_sha(pcm), input_frames=n, sample_rate_hz=RATE,
                  cents=cents, execution_authority=False, quality='NOT_ASSESSED')
    def result(y, state, **extra):
        return y, dict(**common, state=state, output_frames=len(y), output_sha256=_sha(y), **extra)
    if cents == 0:
        return result(pcm.copy(), 'NO_CHANGE')
    import librosa
    ratio = 2**(cents/1200)
    m = round(n*ratio)
    rate = n/m
    x = pcm.astype(np.float64)
    d = librosa.stft(x, n_fft=FFT, hop_length=HOP, center=True, pad_mode='reflect')
    z = librosa.phase_vocoder(d, rate=rate, hop_length=HOP, n_fft=FFT)
    # Centered ISTFT must cover the explicit stretch clock without zero-filling
    # a missing tail. Last nonzero Hann sample lies before center + FFT/2.
    coverage = (z.shape[1]-1)*HOP + FFT//2
    if coverage < m or not np.isfinite(z).all():
        raise ValueError('insufficient stretch coverage')
    v = librosa.istft(z, hop_length=HOP, n_fft=FFT, center=True, length=m)
    if v.shape != (m,) or not np.isfinite(v).all():
        raise ValueError('invalid stretch geometry')
    y = resample(v, n).astype('<f4')
    if y.shape != pcm.shape or not np.isfinite(y).all():
        raise ValueError('invalid final geometry')
    details = dict(method='PHASE_VOCODER_FOURIER_RESAMPLE_V1', stretch_frames=m,
                   stretch_rate=rate, effective_cents=1200*math.log2(m/n),
                   stft_frames=d.shape[1], stretch_stft_frames=z.shape[1],
                   stretch_coverage_frames=coverage, fft=FFT, hop=HOP,
                   librosa=importlib.metadata.version('librosa'),
                   scipy=importlib.metadata.version('scipy'),
                   attempted_peak=float(np.max(abs(y))), attempted_sha256=_sha(y))
    if details['attempted_peak'] > 1:
        return result(pcm.copy(), 'ABSTAIN_PEAK', **details)
    return result(y, 'RENDERED', **details)
