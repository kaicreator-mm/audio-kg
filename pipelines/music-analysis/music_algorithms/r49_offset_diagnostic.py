"""Independent deterministic DC/slow drift diagnostic, not repair permission.

Finite recordings cannot distinguish a constant DC term from an arbitrarily
slow waveform. The result is a stable-offset *candidate*, never a defect label.
No audio output or filter is applied. Thresholds are engineering defaults tested
on independent generated signals, not optimized on songs.
"""
import numpy as np

def diagnose_offset(x, rate):
    if type(rate) is not int or rate not in (44100,48000) or not isinstance(x,np.ndarray) or x.dtype!=np.dtype('<f4') or x.ndim!=2 or x.shape[1]!=2 or not 12*rate<=len(x)<=300*rate or not np.isfinite(x).all():
        raise ValueError('NATIVE_STEREO_OR_DURATION')
    # Equal 1-second native windows plus conservative 4-second groups.
    n=len(x); full=n//rate; k=full//4
    means=np.stack([x[i*rate:(i+1)*rate].mean(axis=0,dtype=np.float64) for i in range(full)])
    rms=np.sqrt(np.mean(x.astype(np.float64)**2,axis=0))
    coarse=means[:4*k].reshape(k,4,2).mean(axis=1)
    global_mean=x.mean(axis=0,dtype=np.float64)
    out=[]
    for ch in range(2):
        m=float(np.median(coarse[:,ch]))
        spread=float(np.max(np.abs(coarse[:,ch]-m)))
        persistence=float(np.mean(np.sign(means[:,ch])==np.sign(m))) if m else 0.
        gm=float(global_mean[ch])
        # Refuse unstable, low energy, or insufficient offset cases. A
        # consistent very slow waveform remains an unavoidable ambiguity.
        if rms[ch]<.001:
            state='LOW_ENERGY_UNDETERMINED'
        elif abs(m)<.001:
            state='NO_STABLE_OFFSET_ABOVE_THRESHOLD'
        elif spread>max(.0005,.25*abs(m)) or abs(gm-m)>max(.0005,.25*abs(m)) or persistence<.9:
            state='NONSTATIONARY_OR_LOW_FREQUENCY_AMBIGUITY'
        else:
            state='STABLE_OFFSET_CANDIDATE'
        out.append(dict(channel=ch,state=state,median_4s=m,global_mean=gm,max_4s_deviation=spread,same_sign_fraction_1s=persistence,rms=float(rms[ch])))
    return dict(rate=rate,frames=n,full_1s_windows=full,full_4s_windows=k,tail_frames=n-4*k*rate,channels=out,interpretation='FINITE_WINDOW_OBSERVATION_NOT_DEFECT',execution_authority=False,repair_authority=False)
