"""Reproducible waveform-level multi-F0 feasibility benchmark."""
import json
import math
import time
import numpy as np
from .vocal_tf import analyze
from .vocal_harmonic_nmf import fit
from .vocal_multi_f0 import from_activations,framewise,decode

GRID=[440*2**((m-69)/12) for m in range(36,87) if 65<=440*2**((m-69)/12)<=1200]

def count(truth,pred):
    # Maximum one-to-one matching of sets <=2 at 50 cents; no singer assignment.
    import itertools
    tp=0
    for t,p in zip(truth,pred):
        best=0
        for n in range(1,min(len(t),len(p))+1):
            for a in itertools.combinations(t,n):
                for b in itertools.permutations(p,n):
                    best=max(best,sum(abs(1200*math.log2(x/y))<=50 for x,y in zip(a,b)))
        tp+=best
    return {"tp":tp,"reference":sum(map(len,truth)),"predicted":sum(map(len,pred))}

def routes(pcm):
    z=analyze(pcm);q=fit(abs(z["stft"]),GRID)
    f=from_activations(q["activations"],GRID)
    return z["centers_samples"],{"top2":framewise(f,False),"cardinality":framewise(f),"joint":decode(f)["sets_hz"]},q["relative_error"]

def run():
    rng=np.random.default_rng(383);t=np.arange(16000)/16000;rows=[];start=time.monotonic()
    for kind in ("single","dual","weak","octave","crossing","gap"):
        for snr in (None,20.,0.):
            for rep in range(2):
                # Non-grid-aligned stationary frequencies; crossing time-dependent.
                a=np.full(len(t),183.2+rep*11.3);b=np.full(len(t),286.3+rep*13.4)
                if kind=="octave":b=2*a
                if kind=="crossing":a=175+140*t;b=315-140*t
                aa=np.ones(len(t));bb=np.zeros(len(t)) if kind=="single" else np.full(len(t),.15 if kind=="weak" else .65)
                if kind=="gap":aa[(t>=.40)&(t<.60)]=0;bb[(t>=.40)&(t<.60)]=0
                def wave(f,g):
                    phase=2*np.pi*np.cumsum(f)/16000
                    return g*sum(np.sin(k*phase)/k for k in range(1,7))
                x=wave(a,aa)+wave(b,bb)
                if snr is not None:
                    n=rng.normal(size=len(t));x+=n*np.linalg.norm(x)/np.linalg.norm(n)*10**(-snr/20)
                centers,pred,err=routes(x);truth=[]
                for c in centers:
                    i=int(round(c));truth.append(sorted([float(f[i]) for f,g in ((a,aa),(b,bb)) if g[i]>0]))
                # Crossing at exactly equal frequencies is not distinct count evidence; deduplicate exact ties.
                truth=[list(dict.fromkeys(q)) for q in truth]
                rows.append({"kind":kind,"snr_db":snr,"rep":rep,"frames":len(centers),"relative_error":err,
                             "routes":{k:count(truth,v) for k,v in pred.items()}})
    return {"format":"audio-kg-r3-multi-f0-feasibility/1","seed":383,"rows":rows,"seconds":round(time.monotonic()-start,3),"scope":"SYNTHETIC_WAVEFORM_ONLY"}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,allow_nan=False))
