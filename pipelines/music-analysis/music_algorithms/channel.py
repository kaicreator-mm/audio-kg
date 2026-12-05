"""Explicit channel projection; no source, ledger or policy dependencies."""
import numpy as np
def mean_mono(samples):
    """Float32 linear PCM frames x 1/2 channels. Return mono and energy evidence.
    Low retained energy can indicate cancellation; it is not stereo quality truth.
    """
    x=np.asarray(samples)
    if x.ndim!=2 or x.shape[1] not in (1,2) or not 0<len(x)<=360*22050 or x.dtype!=np.dtype("<f4") or not np.isfinite(x).all():
        raise ValueError("bounded finite channel PCM")
    mono=np.mean(x,axis=1,dtype=np.float32)
    source=float(np.mean(np.square(x,dtype=np.float64)))
    projected=float(np.mean(np.square(mono,dtype=np.float64)))
    return mono,dict(policy="arithmetic-channel-mean",mean_square_input=source,mean_square_mono=projected,
                     retained_energy_ratio=projected/source if source>1e-20 else None)
