"""Synthetic reference, predeclared before execution; not real-song qualification."""
import itertools,json,time,resource
import numpy as np
import librosa
from r02bi_pitch_diagnostic import pitch_diagnostic
R=16000
def signal(f,family):
    n=np.arange(1,int(4000/f)+1);h=n*f
    if family==0:a=np.exp(-((h-900)/450)**2)+.25*np.exp(-((h-2300)/500)**2)
    else:a=.35*np.exp(-((h-500)/280)**2)+np.exp(-((h-1900)/620)**2)
    a/=np.sqrt(n);a[0]=max(.04,a[0])
    x=np.sum(a[:,None]*np.sin(2*np.pi*h[:,None]*np.arange(R)/R+.37*n[:,None]),axis=0)
    return .15*x/np.max(np.abs(x))
def scale(x,rms):return x*rms/np.sqrt(np.mean(x*x))
def pitch(x):
    hz,v,_=librosa.pyin(x,sr=R,fmin=65,fmax=1200,frame_length=2048,hop_length=512,center=False)
    mask=v & np.isfinite(hz)
    return float(np.median(hz[mask])) if mask.mean()>=.5 else None
def main():
    start=time.perf_counter();rows=[]
    for cond,i,f in itertools.product(("CLEAN","BLEED","REVERB"),range(2),(147,196,294,392)):
        x=signal(f,i)
        if cond=="BLEED":x=x+scale(signal(247,1-i),np.sqrt(np.mean(x*x))*10**(-18/20))
        if cond=="REVERB":
            delay=round(.043*R);x=x+np.r_[np.zeros(delay),x[:-delay]]*.35
        rows.append((cond,i,f,x))
    rows.extend(("NEGATIVE",i,None,x) for i,x in enumerate((np.zeros(R),scale(np.random.default_rng(276).normal(size=R),.04),
        scale(np.cumsum(np.random.default_rng(277).normal(size=R)),.04),scale(np.random.default_rng(278).normal(size=R),.005))))
    out=[]
    def correct(f,h):return f is not None and h is not None and abs(1200*np.log2(h/f))<=50
    def octave(f,h):return f is not None and h is not None and abs(abs(1200*np.log2(h/f))-1200)<=50
    for cond,i,f,x in rows:
        h=pitch(x);d=pitch_diagnostic(x,R,h);a=d["f0"]
        out.append(dict(condition=cond,family=i,reference=f,baseline=h,accepted=a,reason=d["reason"],
                        baseline_correct=bool(correct(f,h)),correct=bool(correct(f,a)),
                        baseline_octave=bool(octave(f,h)),octave=bool(octave(f,a))))
    summary={}
    for cond in ("CLEAN","BLEED","REVERB","NEGATIVE"):
        rr=[x for x in out if x["condition"]==cond]
        summary[cond]=dict(total=len(rr),baseline_accepted=sum(x["baseline"] is not None for x in rr),
            accepted=sum(x["accepted"] is not None for x in rr),baseline_correct=sum(x["baseline_correct"] for x in rr),
            correct=sum(x["correct"] for x in rr),baseline_octaves=sum(x["baseline_octave"] for x in rr),
            octaves=sum(x["octave"] for x in rr))
    pos=[r for r in out if r["reference"] is not None]
    old=sum(r["baseline_octave"] for r in pos);new=sum(r["octave"] for r in pos)
    wrong0=sum(r["baseline"] is not None and not r["baseline_correct"] for r in pos)
    wrong1=sum(r["accepted"] is not None and not r["correct"] for r in pos)
    gate=summary["CLEAN"]["correct"]>=7 and wrong1<=wrong0 and summary["NEGATIVE"]["accepted"]<=summary["NEGATIVE"]["baseline_accepted"] and (new<old if old else True)
    print(json.dumps(dict(format="r02bi-fresh-control/1",numpy=np.__version__,librosa=librosa.__version__,conditions=summary,rows=out,
        pitch_gate=gate,octave_improvement="PASS" if old and new<old else "FAIL" if old else "NOT_ASSESSED",
        wrong_baseline=wrong0,wrong_accepted=wrong1,wall_seconds=time.perf_counter()-start,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024),allow_nan=False))
if __name__=="__main__":main()
