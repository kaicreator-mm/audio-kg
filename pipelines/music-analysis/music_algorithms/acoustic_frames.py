"""Native one-second RMS/peak/over-range observations. Not loudness or mastering truth."""
import numpy as np
from music_algorithms.waveform import describe

def measure(samples,rate):
    x=np.asarray(samples)
    if type(rate) is not int or not 8000<=rate<=96000 or x.ndim!=2 or x.shape[1] not in (1,2) or x.dtype!=np.dtype("<f4") or not 0<len(x)<=30*rate or not np.isfinite(x).all():
        raise ValueError("bounded native acoustic PCM")
    starts=np.arange(0,len(x),rate,dtype=np.int64)
    ends=np.minimum(starts+rate,len(x))
    rows=[describe(x[a:z]) for a,z in zip(starts,ends)]
    return dict(start_frame=starts,end_frame=ends,rms_linear=np.array([v["rms"] for v in rows],dtype="<f4"),
                peak_linear=np.array([v["peak"] for v in rows],dtype="<f4"),
                samples_above_full_scale=np.array([v["above_full_scale"] for v in rows],dtype="<i8"))
