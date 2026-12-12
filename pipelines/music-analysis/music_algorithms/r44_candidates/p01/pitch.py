"""Source-free R4.4 P01 candidates, not registered ACUs.
48 kHz bounded mono float32, full-span offline. No inferred score or authority.
"""
from fractions import Fraction
import numpy as np
from scipy import signal, fft
from p02_p03_reused import SR, Result, _audio, _scalar, _finish, phase_vocoder


def pitch_shift(x, cents):
    """Time stretch followed by rational polyphase resampling, exact duration.
    Distinct spectral route from TD-PSOLA and resample+atempo. Not formant
    preserving or transient safe. A conservative intermediate range failure
    aborts the complete composition; no automatic normalization/fallback.
    """
    x = _audio(x); cents = _scalar(cents, -300, 300)
    if cents == 0:
        return Result(x.copy(), 'IDENTITY', 'NEUTRAL')
    ratio = Fraction(2**(cents/1200)).limit_denominator(256)
    if ratio == 1:
        return Result(x.copy(), 'ABSTAIN', 'RATIO_RESOLUTION')
    inter = phase_vocoder(x, float(ratio))
    if inter.status != 'RENDERED':
        return Result(x.copy(), 'ABSTAIN', 'STRETCH_'+inter.reason)
    y = signal.resample_poly(inter.audio.astype(np.float64), ratio.denominator,
                             ratio.numerator, window=('kaiser', 8.0), padtype='line')
    if abs(len(y)-len(x)) > 1:
        return Result(x.copy(), 'ABSTAIN', 'DURATION_GEOMETRY')
    if len(y) < len(x):
        y = np.pad(y, (0, len(x)-len(y)), mode='edge')
    return _finish(x, y[:len(x)])


def expression_modulate(x, f0_hz, depth_cents, rate_hz):
    """Explicit signed sinusoidal instantaneous frequency modulation of a
    monocomponent analytic signal, with 20 ms endpoint crossfade. No note,
    vibrato phase, or phoneme inference. NOT a general singing voice editor.
    Negative depth inverts the introduced LFO; it does not remove arbitrary
    existing vibrato unless phase and rate are aligned externally.
    """
    x = _audio(x); f0_hz = _scalar(f0_hz, 100, 600)
    depth_cents = _scalar(depth_cents, -60, 60); rate_hz = _scalar(rate_hz, 3, 8)
    if depth_cents == 0:
        return Result(x.copy(), 'IDENTITY', 'NEUTRAL')
    if len(x) < SR:
        return Result(x.copy(), 'ABSTAIN', 'INSUFFICIENT_CYCLES')
    z = x.astype(np.float64)
    if np.sqrt(np.mean(z*z)) < 1e-4:
        return Result(x.copy(), 'ABSTAIN', 'LOW_ENERGY')
    # Global narrowband guard plus interior IF/envelope guards; not a voice detector.
    power = np.abs(fft.rfft(z*signal.windows.hann(len(z), sym=False)))**2
    hz = fft.rfftfreq(len(z), 1/SR)
    band = (hz >= .8*f0_hz) & (hz <= 1.2*f0_hz)
    if float(power[band].sum()/max(power.sum(),1e-30)) < .98:
        return Result(x.copy(), 'ABSTAIN', 'NOT_MONOCOMPONENT')
    pad = 4096
    a = signal.hilbert(np.pad(z, pad, mode='reflect'))[pad:pad+len(z)]
    amp = np.abs(a); phase = np.unwrap(np.angle(a))
    inst = np.diff(phase)*SR/(2*np.pi)
    margin = 2400
    interior = inst[margin:-margin]
    if np.quantile(interior,.01) < .8*f0_hz or np.quantile(interior,.99) > 1.2*f0_hz:
        return Result(x.copy(), 'ABSTAIN', 'UNSTABLE_IF')
    if np.quantile(amp[margin:-margin],.01) < .1*np.median(amp[margin:-margin]):
        return Result(x.copy(), 'ABSTAIN', 'ENVELOPE_DROPOUT')
    t = (np.arange(len(inst))+.5)/SR
    factor = np.exp2(depth_cents*np.sin(2*np.pi*rate_hz*t)/1200)
    delta = np.r_[0., np.cumsum(2*np.pi*inst*(factor-1)/SR)]
    y = np.real(a*np.exp(1j*delta))
    fade = 960; w = .5-.5*np.cos(np.linspace(0,np.pi,fade))
    y[:fade] = z[:fade]*(1-w)+y[:fade]*w
    y[-fade:] = z[-fade:]*w+y[-fade:]*(1-w)
    return _finish(x,y)
