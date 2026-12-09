"""Known pole-frequency controls, no human phoneme labels."""
import numpy as np
from scipy.signal import lfilter
from .vocal_resonance import describe,RATE,SIZE
SHAPES={"a":[750,1200,2500,3500,4400],"i":[300,2300,3000,3800,4500],"u":[350,850,2200,3400,4400]}
def match(ref,pred,tol=150):
    i=j=tp=0;errs=[]
    while i<len(ref) and j<len(pred):
        if abs(ref[i]-pred[j])<=tol:errs.append(abs(ref[i]-pred[j]));tp+=1;i+=1;j+=1
        elif pred[j]<ref[i]-tol:j+=1
        else:i+=1
    return {"tp":tp,"reference":len(ref),"predicted":len(pred),"absolute_errors_hz":errs}
def run():
    rng=np.random.default_rng(37613);out=[]
    for kind,fs in SHAPES.items():
        for f0 in (None,120,240,480,720):
            for rep in (0,1):
                roots=[]
                for f,bw in zip(fs,(80,100,120,180,250)):
                    r=np.exp(-np.pi*bw/RATE);z=r*np.exp(2j*np.pi*f/RATE);roots.extend([z,z.conjugate()])
                a=np.poly(roots).real
                n=4096
                if f0 is None:x=rng.normal(size=n)
                else:
                    phase=np.arange(n)*f0/RATE+rep*.37
                    x=(np.diff(np.floor(phase),prepend=-1)>0).astype(float)
                y=lfilter([1.],a,x)[-SIZE:];y=y/max(abs(y))
                q=describe(y,f0)
                # Score all 5 known poles; also report first three separately
                routes={"order10":[x["hz"] for x in q["order10"]],
                        "agreement":[x["hz"] for x in q["agreement"]],
                        "pitch_guard":[x["hz"] for x in q["agreement"] if x["pitch_support"]!="SPARSE_HARMONICS"]}
                out.append({"shape":kind,"pitch_hz":f0,"rep":rep,"routes":{k:match(fs,v) for k,v in routes.items()},"first_three":{k:match(fs[:3],[x for x in v if x<=(fs[2]+fs[3])/2]) for k,v in routes.items()},"lag_correlation":q["lag_correlation"]})
    return out
