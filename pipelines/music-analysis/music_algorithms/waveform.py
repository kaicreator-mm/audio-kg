"""Local waveform observations, not perceptual or separation quality."""
import numpy as np

def describe(samples):
    x=np.asarray(samples)
    if x.ndim!=2 or x.shape[1] not in (1,2) or not 0<len(x)<=5760000 or not np.isfinite(x).all():
        raise ValueError("bounded finite PCM required")
    p=np.abs(x)
    return dict(peak=float(p.max()),rms=float(np.sqrt(np.mean(np.square(x,dtype=np.float64)))),
                above_full_scale=int(np.count_nonzero(p>1)),sample_values=int(x.size))
