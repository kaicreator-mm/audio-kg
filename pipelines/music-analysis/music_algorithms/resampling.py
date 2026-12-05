"""Bounded whole-stream rational resampling, independent of SAP and storage."""
import math
import numpy as np
import scipy
from scipy.signal import resample_poly

CAP=192*1024**2
def resample_pcm(pcm,source_rate,target_rate,*,max_bytes=CAP):
    """Preserve channel axis; return float32 PCM and exact method description.

    Native half-open interval mapping belongs to the caller. Whole-stream
    context avoids per-segment filter discontinuities. Output length uses
    exact integer nearest/ties-even rounding, not floating-point time.
    """
    R=source_rate;S=target_rate
    if type(R) is not int or type(S) is not int or not 8000<=R<=192000 or not 8000<=S<=96000:
        raise ValueError("resampling rate")
    if not isinstance(pcm,np.ndarray) or pcm.ndim!=2 or pcm.dtype!=np.dtype("<f4") or pcm.shape[1] not in (1,2) or not np.isfinite(pcm).all():
        raise ValueError("resampling input geometry")
    N,C=pcm.shape
    M,rem=divmod(N*S,R)
    M+=int(rem*2>R or (rem*2==R and M%2==1))
    if type(max_bytes) is not int or not 0<max_bytes<=CAP or not 0<M*C*4<=max_bytes:
        raise ValueError("resampling byte bound")
    d=math.gcd(R,S);up=S//d;down=R//d
    method=dict(format="audio-kg-polyphase-resample/1",scipy=scipy.__version__,numpy=np.__version__,
                up=up,down=down,window=["kaiser",5.0],padtype="constant",channel_policy="preserve",
                rounding="source-frame*target-rate/source-rate; ties-even; trim tail only",
                filter_context="whole prepared PCM")
    if R==S:out=pcm
    else:out=resample_poly(pcm,up,down,axis=0,window=("kaiser",5.0),padtype="constant")[:M]
    out=np.ascontiguousarray(out,dtype="<f4")
    if out.shape!=(M,C) or not np.isfinite(out).all():
        raise ValueError("resampling geometry")
    return out,method
