"""Mix energy-change baseline on recurrence's exact block clock.
Not multitrack arrangement analysis or musical section truth.
"""
import numpy as np

def observe(samples, spans, rate):
    x=np.asarray(samples)
    if type(rate) is not int or rate!=22050 or x.ndim!=1 or not 0<len(x)<=360*rate or not np.isfinite(x).all():
        raise ValueError("finite bounded mono")
    at=0; blocks=[]
    for lo,hi in spans:
        if type(lo) is not int or type(hi) is not int or lo!=at or not lo<hi<=len(x):
            raise ValueError("energy block geometry")
        rms=float(np.sqrt(np.mean(np.square(x[lo:hi],dtype=np.float64))))
        blocks.append(dict(interval=[lo,hi],db=float(20*np.log10(max(rms,1e-8))),usable=hi-lo>=2*rate))
        at=hi
    if at!=len(x):raise ValueError("full energy scope")
    # Frozen 6dB adjacent change baseline; no tuning or multitrack claim.
    boundaries=[]
    for a,b in zip(blocks,blocks[1:]):
        d=b["db"]-a["db"]
        if a["usable"] and b["usable"] and abs(d)>=6:
            boundaries.append(dict(frame=b["interval"][0],delta_db=d))
    return dict(blocks=blocks,boundaries=boundaries,threshold_db=6,section_truth="NOT_ASSESSED")
