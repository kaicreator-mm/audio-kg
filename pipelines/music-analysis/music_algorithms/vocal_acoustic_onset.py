"""Acoustic onset evidence and gap-safe pitch-region boundary composition.
These are hypotheses, not complete note events or human-source labels.
"""
import math
import numpy as np
from .vocal_note_segments import segment
from .vocal_pitch_modulation import windows

HOP=256
SIZE=512

def detect(pcm):
    x=np.asarray(pcm,dtype=float)
    if x.ndim!=1 or not 1024<=len(x)<=480000 or not np.isfinite(x).all():raise ValueError("bounded mono PCM")
    peak=float(np.max(abs(x)))
    if peak==0:return []
    x=x/peak
    win=np.hanning(SIZE);eps=1e-12
    rows=[]
    for t in range(SIZE,len(x)-SIZE+1,HOP):
        a,b=x[t-SIZE:t],x[t:t+SIZE]
        u,v=np.linalg.norm(a)/math.sqrt(SIZE),np.linalg.norm(b)/math.sqrt(SIZE)
        if v<.005:rows.append((t,0.,0.,0.));continue
        rise=max(0.,20*math.log10((v+eps)/(u+eps)))
        aa,bb=abs(np.fft.rfft(a*win)),abs(np.fft.rfft(b*win))
        flux=float(np.sum(np.maximum(bb/(bb.sum()+eps)-aa/(aa.sum()+eps),0)))
        score=max(rise/6,flux/.2)
        rows.append((t,score,rise,flux))
    candidates=[]
    for i,(t,s,r,f) in enumerate(rows):
        local=np.array([q[1] for q in rows[max(0,i-12):i+13]])
        med=float(np.median(local));mad=float(np.median(abs(local-med)))
        if s>=max(1.,med+4*mad):candidates.append((t,s,r,f))
    selected=[]
    for t,s,r,f in sorted(candidates,key=lambda z:(-z[1],z[0])):
        if all(abs(t-q["sample"])>=5*HOP for q in selected):
            selected.append({"sample":t,"score":s,"rise_db":r,"normalized_flux":f})
    return sorted(selected,key=lambda q:q["sample"])

def compose(rows,onsets):
    """Only add interior boundaries with >=5 voiced frames on both sides.
    Onsets near pitch boundaries contribute evidence, not another split.
    """
    regions=segment(rows)
    pitch=[b["start_sample"] for a,b in zip(regions,regions[1:]) if b["start_sample"]==a["last_sample"]+HOP]
    evidence={t:{"sample":t,"pitch_step":True,"onset_samples":[]} for t in pitch}
    onset_only=[];rejected=0
    for o in onsets:
        t=o["sample"]
        if type(t)!=int or t<0:raise ValueError("invalid onset clock")
        near=[r for r in regions if r["start_sample"]+5*HOP<=t<=r["last_sample"]-4*HOP]
        close=[k for k in pitch if abs(k-t)<=2*HOP]
        if close:
            k=min(close,key=lambda k:(abs(k-t),k));evidence[k]["onset_samples"].append(t);onset_only.append(k);continue
        if not near:rejected+=1;continue
        r=near[0];k=r["start_sample"]+round((t-r["start_sample"])/HOP)*HOP
        if any(abs(k-z)<5*HOP for z in evidence):rejected+=1;continue
        evidence[k]={"sample":k,"pitch_step":False,"onset_samples":[t]};onset_only.append(k)
    out=[]
    by_tick={t:h for t,h in rows if h is not None and h>0}
    for r in regions:
        start=r["start_sample"];end=r["last_sample"]
        cuts=[start]+sorted(k for k in evidence if start<k<=end)+[end+HOP]
        for a,b in zip(cuts,cuts[1:]):
            q=[(t,by_tick[t]) for t in range(a,b,HOP)]
            out.append({"start_sample":a,"last_sample":b-HOP,"frames":len(q),"median_pitch_hz":float(np.median([h for _,h in q])),"modulation_windows":windows(q)})
    return {"pitch_boundaries":pitch,"onset_boundaries":sorted(set(onset_only)),"union_boundaries":sorted(evidence),"boundary_evidence":[evidence[k] for k in sorted(evidence)],"rejected_onsets":rejected,"regions":out,"identity":"NOT_ASSESSED"}
