"""Two independent whole-song tonal-center candidates on shared chroma.
No verified key, modulation, mode or cadence semantics. Equal native feature scope.
"""
import math,time,unittest
import numpy as np
RATE=22050
HOP=512
LABELS=[(i,m) for i in range(12) for m in ("maj","min")]
def profiles():
    base=[]
    for root,mode in LABELS:
        a=np.zeros(12);scale=(0,2,4,5,7,9,11) if mode=="maj" else (0,2,3,5,7,8,10)
        for k in scale:a[(root+k)%12]=1
        for k,w in ((0,2),(7,1.5),(4 if mode=="maj" else 3,1.)):
            a[(root+k)%12]+=w
        base.append(a/np.linalg.norm(a))
    return np.asarray(base)
def triads():
    a=np.zeros((24,12))
    for j,(r,m) in enumerate(LABELS):a[j,[(r+k)%12 for k in (0,4 if m=="maj" else 3,7)]]=1/math.sqrt(3)
    return a
def rank(s,minimum,margin,*,evidence):
    order=sorted(range(24),key=lambda i:(-float(s[i]),i))
    a,b=order[:2];gap=float(s[a]-s[b])
    return dict(state="CANDIDATE" if evidence and s[a]>=minimum and gap>=margin else "ABSTAIN",label=list(LABELS[a]) if evidence and s[a]>=minimum and gap>=margin else None,best=list(LABELS[a]) if evidence else None,score=float(s[a]) if evidence else None,margin=gap if evidence else None,evidence=evidence)
def histogram(x):
    norm=np.linalg.norm(x,axis=0);valid=norm>1e-8
    if not valid.any():return rank(np.zeros(24),.65,.025,evidence=0)
    v=(x[:,valid]/norm[valid]).mean(axis=1);v/=max(np.linalg.norm(v),1e-8)
    return rank(profiles()@v,.65,.025,evidence=int(valid.sum()))
def transitions(x,frames):
    # Two-second triad observations, reject low/ambiguous matches; collapse contiguous
    # repeated labels but never connect across abstention. Count V-major -> I/i.
    step=round(2*RATE/HOP);prev=None;counts=np.zeros(24,dtype=int);changes=0;usable=0
    A=triads()
    for a in range(0,x.shape[1],step):
        if a*HOP>=frames:break
        v=x[:,a:min(a+step,x.shape[1])].mean(axis=1);n=np.linalg.norm(v)
        if n<=1e-8:prev=None;continue
        s=A@(v/n);j=int(np.argmax(s));top=np.sort(s)[-2:]
        if s[j]<.78 or top[1]-top[0]<.06:prev=None;continue
        usable+=1;cur=LABELS[j]
        if prev is not None and prev!=cur:
            changes+=1
            if prev[1]=="maj" and (prev[0]-cur[0])%12==7:counts[j]+=1
        prev=cur
    q=rank(counts,2,1,evidence=int(counts.sum()))
    q.update(usable_blocks=usable,observed_changes=changes,counts=counts.tolist())
    return q
def observe(chroma,frames):
    x=np.asarray(chroma,dtype=np.float64)
    if type(frames)is not int or not 0<frames<=360*RATE or x.shape!=(12,1+frames//HOP) or not np.isfinite(x).all() or np.any(x<0):raise ValueError("whole chroma")
    t=time.monotonic();a=histogram(x);s1=time.monotonic()-t
    t=time.monotonic();b=transitions(x,frames);s2=time.monotonic()-t
    state="BOTH_ABSTAIN" if a["label"] is None and b["label"] is None else "HISTOGRAM_ONLY" if b["label"] is None else "TRANSITION_ONLY" if a["label"] is None else "AGREE" if a["label"]==b["label"] else "SAME_ROOT_MODE_CONFLICT" if a["label"][0]==b["label"][0] else "ROOT_CONFLICT"
    return dict(histogram=a,transition=b,comparison=state,seconds=dict(histogram=s1,transition=s2),truth="NOT_ASSESSED")
class Tests(unittest.TestCase):
    def test_silence(self):
        N=20*RATE;self.assertEqual(observe(np.zeros((12,1+N//HOP)),N)["comparison"],"BOTH_ABSTAIN")
    def test_dominant(self):
        N=24*RATE;step=round(2*RATE/HOP);x=np.zeros((12,1+N//HOP))
        for j,a in enumerate(range(0,x.shape[1],step)):x[[7,11,2] if j%2==0 else [0,4,7],a:a+step]=1
        self.assertEqual(observe(x,N)["transition"]["label"],[0,"maj"])
    def test_no_gap_bridge(self):
        N=24*RATE;step=round(2*RATE/HOP);x=np.zeros((12,1+N//HOP))
        for j,a in enumerate(range(0,x.shape[1],step)):
            if j%3!=1:x[[7,11,2] if j%3==0 else [0,4,7],a:a+step]=1
        self.assertIsNone(observe(x,N)["transition"]["label"])
    def test_constant(self):
        N=20*RATE;x=np.zeros((12,1+N//HOP));x[[0,4,7]]=1
        self.assertIsNone(observe(x,N)["transition"]["label"])
    def test_geometry(self):
        with self.assertRaises(ValueError):observe(np.zeros((12,2)),20*RATE)
if __name__=="__main__":unittest.main(verbosity=2)
