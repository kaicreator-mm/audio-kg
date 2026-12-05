"""Reusable limited timbre descriptors from the prior known-filter controls.

This candidate is deliberately scoped to one-second 16kHz mono PCM. It does
not infer singer identity or validate F0. The caller must supply an accepted
pitch hypothesis and independent quality/rights evidence. Historical clean
and reverb qualification failed; importing this module does not promote it.
"""
import numpy as np

def frequency_group_descriptor(samples):
    """Original 24 grouped log-power bins, 2048-sample Hann frame."""
    x=np.asarray(samples)
    if x.ndim!=1 or len(x)<2048 or not np.isfinite(x).all():raise ValueError("finite mono PCM")
    y=x[:2048]*np.hanning(2048)
    power=np.abs(np.fft.rfft(y))**2
    return np.array([np.log1p(v.mean()) for v in np.array_split(power,24)])

def harmonic_envelope(samples,rate,f0):
    """Original estimated-F0 prototype, exact 1 Hz FFT bins under fixed scope."""
    x=np.asarray(samples)
    if type(rate) is not int or rate!=16000 or x.shape!=(16000,) or not np.isfinite(x).all():
        raise ValueError("one-second 16kHz mono PCM required")
    if f0 is None or not np.isfinite(f0) or not 65<=f0<=1200:return None
    spectrum=np.abs(np.fft.rfft(x*np.hanning(len(x))))
    h=np.arange(1,int(4000/f0)+1)*f0
    radius=max(1,int(.03*f0))
    a=np.array([spectrum[max(0,round(k)-radius):round(k)+radius+1].max() for k in h])
    env=np.interp(np.linspace(300,3000,24),h,np.log(np.maximum(a,1e-12)))
    env-=env.mean()
    return env if np.isfinite(env).all() and np.linalg.norm(env)>0 else None
