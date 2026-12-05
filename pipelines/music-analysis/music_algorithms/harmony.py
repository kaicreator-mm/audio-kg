"""Major/minor triad candidates from shared 12-bin chroma and frame windows.

No chord truth, meter inference or independent CQT computation. The caller
owns the frame clock and evidence, and may reuse the same chroma for multiple
window strategies. Thresholds preserved from the paired-control prototype.
"""
import numpy as np
T=[];labels=[]
for root in range(12):
    for name,third in (("maj",4),("min",3)):
        v=np.zeros(12);v[[root,(root+third)%12,(root+7)%12]]=1
        T.append(v/np.linalg.norm(v));labels.append((root,name))
T=np.array(T)
def predict_chords(c,windows,hop_frames):
    c=np.asarray(c)
    if c.ndim!=2 or c.shape[0]!=12 or c.shape[1]<1 or not np.isfinite(c).all() or np.any(c<0):
        raise ValueError("finite nonnegative 12-bin chroma")
    if type(hop_frames) is not int or hop_frames<=0:
        raise ValueError("positive native hop")
    if any(type(a) is not int or type(b) is not int or a<0 or b<=a for a,b in windows):
        raise ValueError("native window geometry")
    idx=np.arange(c.shape[1])*hop_frames;out=[]
    for a,b in windows:
        select=(idx>=a)&(idx<b)
        label=None
        if select.any():
            v=c[:,select].mean(axis=1);norm=np.linalg.norm(v)
            score=T@v/norm if norm>1e-8 else np.zeros(24)
            k,j=np.argsort(score)[-2:][::-1]
            if score[k]>=.65 and score[k]-score[j]>=.035:label=labels[k]
        out.append((a,b,label))
    return out
