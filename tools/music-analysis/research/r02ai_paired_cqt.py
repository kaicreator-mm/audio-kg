"""Fresh synthetic engineering comparison, no real-song quality claim."""
import collections,json,time,resource
import numpy as np
import librosa
from tempo_periodicity import candidates
from music_algorithms.rhythm import choose
from beat_reference import compare
R=22050; HOP=512
T=[];labels=[]
for root in range(12):
    for name,third in (("maj",4),("min",3)):
        v=np.zeros(12);v[[root,(root+third)%12,(root+7)%12]]=1
        T.append(v/np.linalg.norm(v));labels.append((root,name))
T=np.array(T)
def wave(m,t):return np.sin(2*np.pi*440*2**((m-69)/12)*t)
def fixture(name,rng):
    if name=="SILENCE":return np.zeros(4*R),[],[]
    if name=="NOISE":return .1*rng.normal(size=4*R),[],[]
    chords=[(0,"maj"),(9,"min"),(5,"maj"),(7,"maj")]
    t=np.arange(2*R)/R;blocks=[]
    for root,kind in chords:
        mid=[48+root,48+root+(4 if kind=="maj" else 3),55+root]
        v=sum(a*(wave(m,t)+.15*wave(m+12,t)) for a,m in zip((.11,.075,.055),mid))
        v*=np.minimum(np.minimum(t/.02,(2-t)/.02),1).clip(0,1)
        blocks.append(v+.025*wave(72+(root+2)%12,t))
    x=np.concatenate(blocks)
    pulse=[]
    if name!="WEAK":
        s=0.;i=0
        while s<8-1e-8:
            p=round(s*R);pulse.append(p)
            m=min(800,len(x)-p);amp=.35 if name!="ALTERNATING" or i%2==0 else .07
            x[p:p+m]+=amp*rng.normal(size=m)*np.exp(-np.arange(m)/110)
            s+=((.36,.64)[i%2] if name=="IRREGULAR" else .5);i+=1
    return x, chords,pulse
def predict(c,windows):
    idx=np.arange(c.shape[1])*HOP;out=[]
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
def score(ref,pred,n):
    count=collections.Counter()
    for p in range(R//20,n,R//10):
        actual=ref[min(p//(2*R),len(ref)-1)] if ref else None
        got=next((v for a,b,v in pred if a<=p<b),None)
        count["negative_false" if got is not None else "negative_abstain" if actual is None else "abstain"]+=0
        if actual is None:count["negative_false" if got is not None else "negative_abstain"]+=1
        else:count["abstain" if got is None else "correct" if got==actual else "wrong"]+=1
    return {k:count[k] for k in ("correct","wrong","abstain","negative_false","negative_abstain")}
def main():
    rng=np.random.default_rng(275);start=time.monotonic();rows=[]
    for name in ("STEADY","ALTERNATING","IRREGULAR","WEAK","SILENCE","NOISE"):
        x,ref,pulse=fixture(name,rng);n=len(x);x=x.astype(np.float32)
        if np.sqrt(np.mean(x*x))<1e-5:
            c=np.zeros((12,1+n//HOP));beat=[]
        else:
            c=librosa.feature.chroma_cqt(y=x,sr=R,hop_length=HOP)
            _,b=librosa.beat.beat_track(y=x,sr=R,hop_length=HOP)
            beat=sorted(set(int(i)*HOP for i in b if 0<=int(i)*HOP<n))
        peaks=candidates(x[:,None],R)
        rule=choose(dict(sample_rate_hz=R,frame_count=n,source_channels=1),beat,peaks)
        bounds=[0]+[i for i in beat if i>0]+[n]
        fixed=list(range(0,n,2*R))+[n]
        arms={"fixed":list(zip(fixed,fixed[1:])),"beat":list(zip(bounds,bounds[1:])),"adaptive":rule["windows"]}
        beat_score=compare([round(i*1000/R) for i in pulse],[round(i*1000/R) for i in beat],round(n*1000/R),70) if pulse else None
        rows.append(dict(case=name,route=rule["route"],reason=rule["reason"],peaks=peaks,beat_count=len(beat),beat_score=beat_score,
                         scores={k:score(ref,predict(c,w),n) for k,w in arms.items()}))
    total={k:{m:sum(r["scores"][k][m] for r in rows) for m in ("correct","wrong","abstain","negative_false","negative_abstain")} for k in ("fixed","beat","adaptive")}
    print(json.dumps(dict(format="r02ai-paired-cqt/1",numpy=np.__version__,librosa=librosa.__version__,rows=rows,total=total,
            wall_seconds=time.monotonic()-start,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,acceptedClaims=0),allow_nan=False))
if __name__=="__main__":main()
