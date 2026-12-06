"""One-second 16kHz vocal candidates, not singer identity or note truth.
Reuse the qualified recipe interfaces; no harmonic envelope or forced F0.
"""
import numpy as np
from music_algorithms.channel import mean_mono
from music_algorithms.pitch import estimate_pyin
from music_algorithms.timbre import frequency_group_descriptor

def observe(samples,rate):
    x=np.asarray(samples)
    if type(rate) is not int or rate!=16000 or x.ndim!=2 or x.shape[1] not in (1,2) or x.dtype!=np.dtype("<f4") or not 16000<=len(x)<=30*rate or len(x)%rate or not np.isfinite(x).all():
        raise ValueError("complete bounded 16kHz vocal windows required")
    rows=[];desc=[];mask=[]
    for a in range(0,len(x),rate):
        y,projection=mean_mono(x[a:a+rate])
        ratio=projection["retained_energy_ratio"]
        if ratio is None or ratio<.1:
            p=dict(f0=None,voiced_coverage=0.);reason="SILENCE_OR_MONO_CANCELLATION"
        else:
            p=estimate_pyin(y,rate);reason="CANDIDATE" if p["f0"] is not None else "INSUFFICIENT_VOICING"
        valid=p["f0"] is not None
        d=frequency_group_descriptor(y) if valid else np.zeros(24)
        rows.append(dict(start_frame=a,end_frame=a+rate,**p,reason=reason,projection=projection))
        desc.append(d);mask.append(valid)
    return rows,np.asarray(desc,dtype="<f4"),np.asarray(mask,dtype=np.bool_)
