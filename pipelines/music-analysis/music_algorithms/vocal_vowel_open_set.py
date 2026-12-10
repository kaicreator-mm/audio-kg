"""Selective vowel-context candidates, not a human-source detector."""
import numpy as np
from .vocal_vowel_context import LABELS,EDGES,SIZE,RATE,fit,costs

def band(frame):
    x=np.asarray(frame,dtype=float)
    if x.shape!=(SIZE,) or not np.isfinite(x).all():raise ValueError("invalid frame")
    f=np.fft.rfftfreq(SIZE,1/RATE)
    power=abs(np.fft.rfft((x-x.mean())*np.hanning(SIZE)))**2
    b=np.array([power[(f>=a)&(f<z)].sum() for a,z in zip(EDGES,EDGES[1:])])
    if b.sum()<=1e-20:return None
    return 10*np.log10(np.maximum(b/b.sum(),1e-6))

def score(x,model):
    a=np.asarray(x,dtype=float)
    if a.shape!=(12,) or not np.isfinite(a).all():raise ValueError("band geometry")
    d=costs(a,model)
    if d.shape!=(5,) or not np.isfinite(d).all() or np.any(d<0):raise ValueError("cost geometry")
    i=np.argsort(d,kind="stable")
    return LABELS[int(i[0])],float(d[i[0]]),float(d[i[1]]-d[i[0]])

def calibrate(rows):
    singers=sorted({x["singer"] for x in rows})
    if len(singers)<3:raise ValueError("singer groups")
    distances=[];margins=[]
    for s in singers:
        train=[x for x in rows if x["singer"]!=s]
        model=fit(train,"band")
        for r in rows:
            if r["singer"]!=s:continue
            for f in r["features"]:
                pred,d,m=score(f["band"],model)
                if pred==r["label"]:distances.append(d);margins.append(m)
    if not distances:raise ValueError("no correct calibration windows")
    return {"distance_max":float(np.quantile(distances,.9)),"margin_min":float(np.quantile(margins,.1)),"correct_calibration_windows":len(distances)}

def classify(x,model,threshold):
    if x is None:return {"state":"NO_BAND_EVIDENCE","forced":None,"distance":None,"margin":None,"distance_only":None,"selective":None}
    pred,d,m=score(x,model)
    a=threshold["distance_max"];b=threshold["margin_min"]
    if not np.isfinite([a,b]).all() or min(a,b)<0:raise ValueError("threshold")
    return {"state":"CANDIDATE_ONLY" if d<=a and m>=b and m>0 else "UNKNOWN",
            "forced":pred,"distance":d,"margin":m,"distance_only":pred if d<=a else None,
            "selective":pred if d<=a and m>=b and m>0 else None}
