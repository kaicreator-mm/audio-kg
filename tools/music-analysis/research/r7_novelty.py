"""R7 multiscale checkerboard novelty on normalized one-second chroma profiles.
Not a section-label classifier. Shared full-song chroma, bounded square matrix.
"""
import numpy as np
from scipy import signal
import unittest
RATE=22050
HOP=512
def observe(chroma,rate,hop,frames):
    x=np.asarray(chroma,dtype=np.float64)
    if (rate,hop)!=(RATE,HOP) or type(frames)is not int or not 0<frames<=360*rate or x.shape!=(12,1+frames//hop) or not np.isfinite(x).all() or np.any(x<0):
        raise ValueError("whole novelty geometry")
    step=round(rate/hop);starts=list(range(0,frames,step*hop));v=[];usable=[]
    for lo in starts:
        hi=min(frames,lo+step*hop);a=x[:,lo//hop:(hi+hop-1)//hop].mean(axis=1)
        n=float(np.linalg.norm(a));usable.append(n>1e-8 and hi-lo>=rate*.5);v.append(a/max(n,1e-8))
    A=np.asarray(v);S=np.clip(A@A.T,0,1);n=len(A);scales=(4,8);curves=[]
    for w in scales:
        curve=np.zeros(n);mask=np.zeros(n,dtype=bool)
        for k in range(w,n-w+1):
            if not all(usable[k-w:k+w]):continue
            l=S[k-w:k,k-w:k];r=S[k:k+w,k:k+w];cross=S[k-w:k,k:k+w]
            curve[k]=max(0.,float((l.mean()+r.mean())*.5-cross.mean()));mask[k]=True
        curves.append((curve,mask))
    score=np.maximum.reduce([z[0] for z in curves]);valid=np.logical_or.reduce([z[1] for z in curves])
    threshold=max(.10,float(np.quantile(score[valid],.85))) if valid.any() else None
    peaks=signal.find_peaks(score,height=threshold,distance=4)[0] if threshold is not None else []
    boundaries=[dict(frame=starts[int(k)],novelty=float(score[k]),scales=[w for w,(z,m) in zip(scales,curves) if m[k] and z[k]>=threshold]) for k in peaks if valid[k]]
    return dict(format="audio-kg-r7-checkerboard-novelty/1",state="CANDIDATE" if valid.any() else "INSUFFICIENT_FEATURES",blocks=n,usable_blocks=sum(usable),evaluated_centers=int(valid.sum()),threshold=threshold,boundaries=boundaries,section_truth="NOT_ASSESSED")
class Tests(unittest.TestCase):
    def test_constant(self):
        n=32*RATE;z=observe(np.ones((12,1+n//HOP)),RATE,HOP,n);self.assertEqual(z["boundaries"],[])
    def test_step(self):
        n=40*RATE;x=np.zeros((12,1+n//HOP));k=(20*RATE)//HOP;x[0,:k]=1;x[6,k:]=1
        z=observe(x,RATE,HOP,n);self.assertTrue(any(abs(b["frame"]-20*RATE)<=2*RATE for b in z["boundaries"]))
    def test_silence(self):
        n=20*RATE;self.assertEqual(observe(np.zeros((12,1+n//HOP)),RATE,HOP,n)["state"],"INSUFFICIENT_FEATURES")
    def test_geometry(self):
        with self.assertRaises(ValueError):observe(np.zeros((12,3)),RATE,HOP,20*RATE)
if __name__=="__main__":unittest.main(verbosity=2)
