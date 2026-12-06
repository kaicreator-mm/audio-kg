"""Candidate implementation: independent computational checks, not pitch truth."""
import numpy as np

def pitch_diagnostic(samples,rate,f0):
    x=np.asarray(samples,dtype=np.float64)
    if x.ndim!=1 or len(x)<rate//10 or not np.isfinite(x).all():
        raise ValueError("mono finite interval required")
    if f0 is None or not np.isfinite(f0) or not 65<=f0<=1200:
        return {"accepted":False,"reason":"NO_BASELINE_F0","f0":None,"candidates":[]}
    x=x-x.mean()
    if np.linalg.norm(x)<1e-9:
        return {"accepted":False,"reason":"SILENCE","f0":None,"candidates":[]}
    def corr(f):
        lag=round(rate/f)
        vals=[]
        for d in range(max(1,lag-1),min(len(x)-1,lag+2)):
            a=x[:-d];b=x[d:]
            n=np.linalg.norm(a)*np.linalg.norm(b)
            vals.append(float(np.dot(a,b)/n) if n>0 else 0.)
        return max(vals) if vals else 0.
    powers=np.abs(np.fft.rfft(x*np.hanning(len(x))))**2
    def harmonics(f):
        h=np.arange(1,int(min(4000,rate/2)/f)+1)
        bins=np.rint(h*f*len(x)/rate).astype(int)
        p=np.array([powers[max(0,k-1):k+2].sum() for k in bins])
        return float(p[::2].sum()/p.sum()) if p.sum()>0 else 0.
    current=corr(f0);odd=harmonics(f0)
    candidates=[{"hz":float(f),"correlation":corr(f)} for f in (f0/2,f0,f0*2) if 65<=f<=1200]
    reason="ACCEPTED"
    if current<.55:reason="WEAK_PERIODICITY"
    elif any(abs(z["hz"]-f0)>1 and z["correlation"]>current+.10 for z in candidates):
        reason="OCTAVE_CONFLICT"
    elif f0*2<=1200 and corr(f0*2)>=current-.03 and odd<.08:
        reason="DOUBLE_AMBIGUITY"
    return {"accepted":reason=="ACCEPTED","reason":reason,"f0":float(f0) if reason=="ACCEPTED" else None,
            "candidates":candidates,"current_correlation":current,"odd_power_ratio":odd}


def pyin_frames(samples,rate):
    """Expose the original fixed-window pYIN frames without a second DSP call."""
    x=np.asarray(samples)
    if type(rate) is not int or rate!=16000 or x.shape!=(16000,) or not np.isfinite(x).all():
        raise ValueError("one-second 16kHz mono PCM required")
    import librosa
    hz,v,_=librosa.pyin(x,sr=rate,fmin=65,fmax=1200,frame_length=2048,hop_length=512,center=False)
    mask=v & np.isfinite(hz)
    return hz,mask


def estimate_pyin(samples,rate):
    """Original one-second 16kHz median pYIN candidate, with voiced coverage."""
    hz,mask=pyin_frames(samples,rate)
    coverage=float(mask.mean())
    return {"f0":float(np.median(hz[mask])) if coverage>=.5 else None,"voiced_coverage":coverage}
