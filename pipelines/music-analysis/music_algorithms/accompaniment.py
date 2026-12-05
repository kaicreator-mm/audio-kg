"""Existing accompaniment spectral peak and triad candidates, not harmonic truth."""
import math
import numpy as np
from scipy import signal
NAMES=("C","C#","D","D#","E","F","F#","G","G#","A","A#","B")
LABELS=[f"{NAMES[r]}:{q}" for r in range(12) for q in ("maj","min")]
T=np.zeros((24,12))
for r in range(12):
    for i,third in enumerate((4,3)):
        T[2*r+i,[r,(r+third)%12,(r+7)%12]]=1/math.sqrt(3)
def chroma(samples,rate,low,high):
    """Average peak magnitude across channels and local 0.5s windows."""
    n=max(1,round(.5*rate));hop=max(1,n//2);fft=1<<(2*n-1).bit_length()
    if len(samples)<n//2 or np.sqrt(np.mean(np.square(samples,dtype=np.float64)))<1e-5:
        return np.zeros(12)
    win=np.hanning(n);out=np.zeros(12)
    for a in range(0,max(1,len(samples)-n+1),hop):
        x=samples[a:a+n]
        if len(x)<n:x=np.pad(x,((0,n-len(x)),(0,0)))
        mag=np.mean(np.abs(np.fft.rfft(x*win[:,None],n=fft,axis=0)),axis=1)
        k,_=signal.find_peaks(mag)
        k=k[(k*rate/fft>=low)&(k*rate/fft<=high)]
        if len(k)==0:continue
        k=k[mag[k]>=.07*mag[k].max()]
        for j in k:
            a0,b,c=np.log(np.maximum(mag[j-1:j+2],1e-12))
            shift=np.clip(.5*(a0-c)/(a0-2*b+c) if a0-2*b+c else 0.,-.5,.5)
            hz=(j+shift)*rate/fft
            midi=69+12*math.log2(hz/440.)
            if abs(midi-round(midi))<=.35:
                out[round(midi)%12]+=mag[j]
    return out/max(float(out.sum()),1e-12)
def estimate(other,other_rate,bass,bass_rate):
    a=chroma(other,other_rate,110,2000)
    b=chroma(bass,bass_rate,45,500)
    score=T@a/max(float(np.linalg.norm(a)),1e-12)
    best,second=np.argsort(-score,kind="stable")[:2]
    margin=float(score[best]-score[second])
    # Don't force a triad on one/two pitches, silence or a weak template.
    active=int(np.sum(a>=max(.07,.15*float(a.max()))))
    label=LABELS[best] if active>=3 and score[best]>=.7 and margin>=.035 else None
    bass_pc=NAMES[int(np.argmax(b))] if b.max()>=.35 else None
    return {"label":label,"similarity":float(score[best]),"margin":margin,
            "active_pitch_classes":active,"bass_pitch_class_candidate":bass_pc}
