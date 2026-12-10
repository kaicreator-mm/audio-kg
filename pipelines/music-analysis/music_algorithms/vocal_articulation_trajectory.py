"""Coarse time-varying spectral-envelope evidence, not a source classifier."""
import numpy as np
RATE=16000
SIZE=1024
HOP=256
EDGES=np.geomspace(150,6000,13)

def describe(samples):
    x=np.asarray(samples,dtype=float)
    if x.ndim!=1 or not SIZE<=len(x)<=480000 or not np.isfinite(x).all():raise ValueError("bounded finite mono audio")
    frames=np.lib.stride_tricks.sliding_window_view(x,SIZE)[::HOP]
    f=np.fft.rfftfreq(SIZE,1/RATE)
    p=abs(np.fft.rfft((frames-frames.mean(axis=1,keepdims=True))*np.hanning(SIZE),axis=1))**2
    b=np.stack([p[:,(f>=a)&(f<c)].sum(axis=1) for a,c in zip(EDGES,EDGES[1:])],axis=1)
    total=b.sum(axis=1)
    valid=(total>0)&(total>=max(total)*1e-4)
    log=np.zeros_like(b)
    log[valid]=10*np.log10(np.maximum(b[valid]/total[valid,None],1e-6))
    support=valid[8:]&valid[:-8]
    # Sparse changes in one or two bands must not vanish in a band median.
    delta=np.mean(abs(log[8:]-log[:-8]),axis=1)[support]
    return {"frames":len(frames),"eligible":int(valid.sum()),"pairs":int(support.sum()),
            "median_change_db":float(np.median(delta)) if len(delta) else None,
            "median_band_db":np.median(log[valid],axis=0).tolist() if valid.any() else None,
            "band_edges_hz":EDGES.tolist(),"identity":"NOT_ASSESSED"}

def order(a,b):
    """Experimental directional rule, ties/absent support abstain."""
    x,y=a["median_change_db"],b["median_change_db"]
    if x is None or y is None or abs(x-y)<=1e-9:return "ABSTAIN"
    return "A" if x>y else "B"
