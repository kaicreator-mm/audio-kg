"""Bounded correlation-guided epoch challenger, not glottal ground truth."""
import numpy as np

def track_correlated_epochs(pcm, pitch_rows, start, stop):
    x=np.asarray(pcm)
    p=np.asarray(pitch_rows,dtype=float)
    if x.dtype!=np.dtype("<f4") or x.ndim!=1 or not 4800<=len(x)<=1440000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        return None
    if p.ndim!=2 or p.shape[1]!=2 or len(p)<12 or not np.isfinite(p).all() or np.any(np.diff(p[:,0])<=0) or np.any((p[:,1]<80)|(p[:,1]>600)):
        return None
    if not (0<=start<stop<=len(x)) or p[0,0]>start or p[-1,0]<stop or np.max(np.diff(p[:,0]))>1200:return None
    def period(t):return 48000/float(np.interp(t,p[:,0],p[:,1]))
    seed_end=min(stop,start+int(period(start)))
    m=[start+int(np.argmax(x[start:seed_end]))]
    while True:
        k=m[-1]; per=period(k); pred=k+per
        radius=max(16,int(.45*per))
        lo=max(k+80,int(pred-.15*per),radius)
        hi=min(stop,int(pred+.15*per)+1,len(x)-radius)
        if hi<=lo or pred+.15*per>=stop:break
        if k<radius or k+radius>=len(x):return None
        template=x[k-radius:k+radius+1].astype(float)
        template-=template.mean(); norm=np.linalg.norm(template)
        if norm<1e-8:return None
        c=np.arange(lo,hi)
        frames=x[c[:,None]+np.arange(-radius,radius+1)].astype(float)
        frames-=frames.mean(axis=1,keepdims=True)
        denom=np.linalg.norm(frames,axis=1)*norm
        corr=np.divide(frames@template,denom,out=np.full(len(c),-1.),where=denom>1e-8)
        i=int(np.argmax(corr-.05*np.abs(c-pred)/per))
        if corr[i]<.65:return None
        m.append(int(c[i]))
        if len(m)>2400:return None
    if len(m)<12:return None
    d=np.diff(m)
    if np.any(d<80) or np.any(d>960) or np.any(np.abs(np.diff(d))>.25*d[:-1]) or not 9600<=m[-2]-m[1]<=144000:return None
    return np.array(m,dtype=np.int64)
