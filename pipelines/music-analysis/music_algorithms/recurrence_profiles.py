"""Research recurrence profile extraction, same geometry as immutable P04 v1."""
import numpy as np

def block_profiles(chroma,rate,hop,frames):
    x=np.asarray(chroma)
    if type(rate) is not int or rate!=22050 or type(hop) is not int or hop!=512 or type(frames) is not int or not 0<frames<=360*rate:
        raise ValueError("recurrence recipe geometry")
    if x.ndim!=2 or x.shape!=(12,1+frames//hop) or not np.isfinite(x).all() or np.any(x<0):
        raise ValueError("recurrence chroma geometry")
    block=max(1,round(4*rate/hop));seq=[];spans=[];valid=[]
    for i in range(0,x.shape[1],block):
        lo=i*hop
        if lo>=frames:break
        hi=min(frames,(i+block)*hop)
        v=x[:,i:min(i+block,x.shape[1])].mean(axis=1)
        n=float(np.linalg.norm(v))
        valid.append(n>1e-8 and hi-lo>=2*rate)
        seq.append(v/max(n,1e-8));spans.append([lo,hi])
    return np.asarray(seq),spans,valid,block*hop
