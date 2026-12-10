"""Vowel-context candidates from sustained voice; not general phoneme recognition."""
import numpy as np
from .vocal_source_filter import describe as cepstrum
LABELS=("a","e","i","o","u")
SIZE=2048
RATE=16000
EDGES=np.geomspace(150,6000,13)
def features(frame,hz):
    x=np.asarray(frame,dtype=float)
    if x.shape!=(SIZE,) or not np.isfinite(x).all() or not np.isfinite(hz) or not 65<=hz<=1200:raise ValueError("frame/pitch")
    c=cepstrum(x)
    if c is None:return None
    f=np.fft.rfftfreq(SIZE,1/RATE);p=abs(np.fft.rfft((x-x.mean())*np.hanning(SIZE)))**2
    b=np.array([p[(f>=a)&(f<z)].sum() for a,z in zip(EDGES,EDGES[1:])])
    if b.sum()<=0:return None
    band=10*np.log10(np.maximum(b/b.sum(),1e-6))
    cep=np.array(c["log_envelope"])
    return {"pitch":[float(np.log2(hz))],"band":band.tolist(),"cepstrum":cep.tolist(),"combined":np.r_[band,cep].tolist()}
def aggregate(frames,route):
    if not frames:raise ValueError("no frames")
    return np.median(np.array([x[route] for x in frames]),axis=0)
def fit(train,route):
    if not train or set(x["label"] for x in train)!=set(LABELS):raise ValueError("class coverage")
    x=np.array([aggregate(r["features"],route) for r in train]);mu=x.mean(axis=0);scale=np.maximum(x.std(axis=0),1e-6)
    z=(x-mu)/scale
    cent=np.stack([z[[r["label"]==k for r in train]].mean(axis=0) for k in LABELS])
    return mu,scale,cent
def costs(x,model):
    mu,scale,c=model
    z=(np.asarray(x)-mu)/scale
    return np.mean((z[...,None,:]-c)**2,axis=-1)
def cross_singer(rows):
    singers=sorted(set(x["singer"] for x in rows))
    if len(singers)<3 or any(sorted(x["label"] for x in rows if x["singer"]==s)!=list(LABELS) for s in singers):raise ValueError("balanced speaker groups required")
    out=[]
    for s in singers:
        train=[x for x in rows if x["singer"]!=s];test=[x for x in rows if x["singer"]==s]
        for route in ("pitch","band","cepstrum","combined"):
            model=fit(train,route)
            for r in test:
                d=costs(aggregate(r["features"],route),model);pred=LABELS[int(np.argmin(d))]
                out.append({"singer":s,"id":r["id"],"label":r["label"],"route":route,"prediction":pred,"costs":d.tolist()})
    return out
