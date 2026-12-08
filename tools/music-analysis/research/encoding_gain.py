"""Scoped deterministic gain-preserving PCM16 candidate, not default encoder."""
import io, wave, hashlib, math
import numpy as np
from music_algorithms.encoding import encode_pcm16, CAP

def encode_candidate(samples,rate,*,max_bytes=CAP):
    if not isinstance(samples,np.ndarray) or samples.ndim!=2 or samples.dtype!=np.dtype("<f4") or not len(samples) or samples.shape[1] not in (1,2) or not np.isfinite(samples).all():
        raise ValueError("gain input geometry")
    peak=float(np.max(np.abs(samples)))
    # Never amplify, keep one positive-code step of margin for rounding.
    gain=min(1.,(32766/32768)/peak) if peak else 1.
    y=np.asarray(samples.astype(np.float64)*gain,dtype="<f4")
    raw,method=encode_pcm16(y,rate,max_bytes=max_bytes)
    if method["clipped_samples"]!=0:raise ValueError("gain candidate saturation")
    return raw,dict(method,format="pcm16-wav-gain-candidate/1",gain=gain,peak_linear=peak,gain_db=20*math.log10(gain),default_eligible=False)
def fidelity(samples,raw,gain):
    if not 0<gain<=1:raise ValueError("gain")
    with wave.open(io.BytesIO(raw),"rb") as f:
        if (f.getnframes(),f.getnchannels(),f.getsampwidth(),f.getcomptype())!=(len(samples),samples.shape[1],2,"NONE"):raise ValueError("fidelity geometry")
        q=np.frombuffer(f.readframes(len(samples)),dtype="<i2").reshape(samples.shape)
    # Compare to the original linear amplitude after inverse recorded gain.
    # Block accumulation bounds float64 temporaries.
    sq=0.;peak=0.
    for start in range(0,len(samples),65536):
        d=q[start:start+65536].astype(np.float64)/(32768*gain)-samples[start:start+65536]
        sq+=float(np.sum(d*d));peak=max(peak,float(np.max(np.abs(d))))
    return dict(rmse=math.sqrt(sq/samples.size),max_abs_error=peak,sample_count=samples.size)
