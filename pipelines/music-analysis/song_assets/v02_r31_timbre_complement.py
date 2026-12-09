"""F0-independent spectral descriptors complementary to conditional harmonic analysis."""
import numpy as np
from music_algorithms.vocal_source_filter import describe as cepstral
from music_algorithms.vocal_resonance import describe as resonance
from v02_r31_reference_observer import SIZE,GROUP

def complement(pcm, baseline):
    x=np.asarray(pcm)
    if x.ndim!=1 or len(x)!=baseline["samples"] or not np.isfinite(x).all() or np.max(np.abs(x))>1 or baseline["relative_rate"]!=16000 or baseline["group_samples"]!=GROUP or baseline["tail_samples"]!=len(x)%GROUP:
        raise ValueError("role geometry")
    groups=baseline["groups"]
    if len(groups)!=len(x)//GROUP:raise ValueError("group inventory")
    out=[]
    for i,g in enumerate(groups):
        start=i*GROUP
        if (g["relative_start"],g["relative_end_exclusive"],g["frame_centers"])!=(start,start+GROUP,[start+j*SIZE+SIZE//2 for j in range(6)]):
            raise ValueError("group geometry")
        frames=[]
        for j,(center,hz) in enumerate(zip(g["frame_centers"],g["pitches_hz"])):
            a=center-SIZE//2;b=center+SIZE//2
            frame=x[a:b];c=cepstral(frame);r=resonance(x[center-512:center+512],pitch_hz=hz)
            frames.append(dict(cepstral_support=[a,b],resonance_support=[center-512,center+512],pitch_hz=hz,rms=float(np.sqrt(np.mean(frame.astype(float)**2))),cepstral=c,resonance=r))
        if len(frames)!=6:raise ValueError("frame inventory")
        out.append(dict(relative_start=start,relative_end_exclusive=start+GROUP,harmonic_state=g["state"],frames=frames))
    return baseline|{"complementary":{"scope":"SPECTRAL_DESCRIPTORS_NOT_FORMANT_OR_SOURCE_TRUTH","groups":out,"tail_samples":baseline["tail_samples"],"acceptedClaims":0}}
