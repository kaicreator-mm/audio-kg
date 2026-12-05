"""Known-filter synthetic delta. No real singer or identity truth."""
import itertools,json,time
import numpy as np
import librosa
from r02b_timbre_control import signal,dist,RATE,GRID

def evaluate(x):
    y=x[:2048]*np.hanning(2048)
    power=np.abs(np.fft.rfft(y))**2
    base=np.array([np.log1p(v.mean()) for v in np.array_split(power,24)])
    hz,voiced,prob=librosa.pyin(x,sr=RATE,fmin=65,fmax=1200,frame_length=2048,hop_length=512,center=False)
    valid=voiced & np.isfinite(hz)
    coverage=float(valid.mean())
    if coverage<.5:return base,None,None,coverage
    f=float(np.median(hz[valid]))
    spectrum=np.abs(np.fft.rfft(x*np.hanning(len(x))))
    h=np.arange(1,int(4000/f)+1)*f
    radius=max(1,int(.03*f))
    a=np.array([spectrum[max(0,round(k)-radius):round(k)+radius+1].max() for k in h])
    env=np.interp(GRID,h,np.log(np.maximum(a,1e-12)))
    env-=env.mean()
    if not np.isfinite(env).all() or np.linalg.norm(env)==0:return base,None,f,coverage
    return base,env,f,coverage

def main():
    start=time.perf_counter()
    rows=[]
    for condition,i,f in itertools.product(("CLEAN","BLEED","REVERB"),range(2),(110,220,330)):
        x=signal(f,.15,i)
        if condition=="BLEED":
            bleed=signal(247,.15,1-i)
            x=x+bleed*np.sqrt(np.mean(x*x)/np.mean(bleed*bleed))*10**(-15/20)
        elif condition=="REVERB":
            delay=round(.031*RATE); x=x+np.r_[np.zeros(delay),x[:-delay]]*.30
        a,b,h,c=evaluate(x)
        correct=h is not None and abs(1200*np.log2(h/f))<=50
        rows.append(dict(condition=condition,family=i,f0=f,estimated=h,coverage=c,correct=bool(correct),base=a,candidate=b))
    out={}
    for condition in ("CLEAN","BLEED","REVERB"):
        rr=[r for r in rows if r["condition"]==condition]
        result={"total":len(rr),"usable":sum(r["candidate"] is not None for r in rr),"correct":sum(r["correct"] for r in rr)}
        for key in ("base","candidate"):
            # Only report matched ratio on all inputs; no selection-biased omissions.
            ratio=None
            if all(r[key] is not None for r in rr):
                same=[];between=[]
                for a,b in itertools.combinations(rr,2):
                    if a["family"]==b["family"]:same.append(dist(a[key],b[key]))
                    elif a["f0"]==b["f0"]:between.append(dist(a[key],b[key]))
                den=float(np.median(between))
                if den>0:ratio=float(np.median(same))/den
            result[key+"_ratio"]=ratio
        result["gate"]=bool(result["correct"]>=(6 if condition=="CLEAN" else 5) and result["usable"]>=(6 if condition=="CLEAN" else 5) and result["candidate_ratio"] is not None and result["base_ratio"] is not None and result["candidate_ratio"]<result["base_ratio"])
        out[condition]=result
    elapsed=time.perf_counter()-start
    print(json.dumps(dict(format="r02b-estimated-f0-delta/1",numpy=np.__version__,librosa=librosa.__version__,rows=[{k:v for k,v in r.items() if k not in ("base","candidate")} for r in rows],conditions=out,wall_seconds=elapsed,within_budget=elapsed<=120,real_singer_claims=0),allow_nan=False,sort_keys=True))
if __name__=="__main__":main()
