"""Predeclared synthetic reference experiment, never used as production truth."""
import itertools,json,time,resource
import numpy as np
from r02bi_fresh_control import signal,scale,R
from music_algorithms.pitch import estimate_pyin,pitch_diagnostic
from music_algorithms.timbre import frequency_group_descriptor,harmonic_envelope

def distance(a,b):
    d=float(np.linalg.norm(a)*np.linalg.norm(b))
    return float(np.clip(1-np.dot(a,b)/d,0,2)) if d>0 else None
def matched(rows,key):
    if not all(r[key] is not None for r in rows):return None
    same=[];between=[]
    for a,b in itertools.combinations(rows,2):
        d=distance(a[key],b[key])
        if d is None:return None
        if a["family"]==b["family"]:same.append(d)
        elif a["f0"]==b["f0"]:between.append(d)
    den=float(np.median(between))
    num=float(np.median(same))
    return dict(within_pairs=len(same),between_pairs=len(between),within_median=num,between_median=den,ratio=num/den if den>0 else None)

def main():
    start=time.perf_counter();rows=[];challenge=[]
    for cond,i,f in itertools.product(("CLEAN","BLEED","REVERB"),range(2),(155,207,277,415)):
        x=signal(f,i)
        if cond=="BLEED":x=x+scale(signal(247,1-i),np.sqrt(np.mean(x*x))*10**(-18/20))
        if cond=="REVERB":
            d=round(.043*R);x=x+np.r_[np.zeros(d),x[:-d]]*.35
        p=estimate_pyin(x,R);decision=pitch_diagnostic(x,R,p["f0"]);h=decision["f0"]
        env=harmonic_envelope(x,R,h) if h is not None else None
        rows.append(dict(condition=cond,family=i,f0=f,estimated=p["f0"],accepted=h,coverage=p["voiced_coverage"],
                         correct=bool(h is not None and abs(1200*np.log2(h/f))<=50),reason=decision["reason"],
                         baseline=frequency_group_descriptor(x),candidate=env))
        if cond=="CLEAN":
            for label,guess in (("correct",f),("half",f/2),("double",f*2)):
                d=pitch_diagnostic(x,R,guess)
                challenge.append(dict(family=i,f0=f,hypothesis=label,guess=guess,accepted=d["accepted"],reason=d["reason"]))
    summary={}
    for cond in ("CLEAN","BLEED","REVERB"):
        rr=[r for r in rows if r["condition"]==cond]
        a,b=matched(rr,"baseline"),matched(rr,"candidate")
        correct=sum(r["correct"] for r in rr);usable=sum(r["candidate"] is not None for r in rr)
        summary[cond]=dict(total=len(rr),correct=correct,accepted=sum(r["accepted"] is not None for r in rr),usable=usable,
                           baseline=a,candidate=b,gate=bool(correct==usable==8 and a and b and a["ratio"] is not None and b["ratio"] is not None and b["ratio"]<a["ratio"]))
    counts={k:{"total":sum(x["hypothesis"]==k for x in challenge),"accepted":sum(x["hypothesis"]==k and x["accepted"] for x in challenge)} for k in ("correct","half","double")}
    print(json.dumps(dict(format="r02bi-timbre-octave-control/1",conditions=summary,injected_hypotheses=counts,challenge=challenge,
                          rows=[{k:v for k,v in r.items() if k not in ("baseline","candidate")} for r in rows],
                          wall_seconds=time.perf_counter()-start,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,acceptedClaims=0),allow_nan=False))
if __name__=="__main__":main()
