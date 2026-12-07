"""Fixed four-second chroma novelty and recurrence; not section labels.

Adapted from existing explicit_features.harmonic_structure: same cosine,
80th percentile novelty floor .15, nonadjacent separation >=3 blocks,
similarity >=.95, maximum 40 pairs. Invalid/near-zero blocks abstain.
No waveform recomputation, source access or policy.
"""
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

def observe(chroma,rate,hop,frames):
    A,spans,valid,block_frames=block_profiles(chroma,rate,hop,frames)
    adjacent=[(i,float(np.clip(1-np.dot(A[i-1],A[i]),0,2))) for i in range(1,len(A)) if valid[i-1] and valid[i]]
    threshold=max(.15,float(np.quantile([v for _,v in adjacent],.8))) if adjacent else None
    boundaries=[dict(frame=spans[i][0],novelty=v) for i,v in adjacent if len(A)>2 and v>=threshold]
    pairs=[]
    for i in range(len(A)):
        for j in range(i+3,len(A)):
            if valid[i] and valid[j]:
                score=float(np.clip(np.dot(A[i],A[j]),-1,1))
                if score>=.95:pairs.append(dict(a=spans[i],b=spans[j],similarity=score))
    pairs=sorted(pairs,key=lambda z:(-z["similarity"],z["a"][0],z["b"][0]))[:40]
    return dict(state="CANDIDATE" if sum(valid)>=3 else "INSUFFICIENT_FEATURES",block_frames=block_frames,
                blocks=[dict(interval=s,usable=v) for s,v in zip(spans,valid)],novelty_threshold=threshold,
                boundaries=boundaries,repetition_pairs=pairs,section_truth="NOT_ASSESSED")
