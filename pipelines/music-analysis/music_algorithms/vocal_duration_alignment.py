"""Ordered explicit-duration semi-Markov alignment, not phoneme recognition."""
import math
import numpy as np

def align(emission_cost, duration_bounds, duration_prior=None):
    """Min-cost complete monotone segmentation, each ordered state once.
    emission_cost[T,S], finite >=0; duration_bounds inclusive frame counts.
    duration_prior per state maps allowed durations to nonnegative costs.
    Impossible geometry returns None; no insertion, skip or hidden interpolation.
    """
    e=np.asarray(emission_cost,dtype=float)
    if e.ndim!=2 or not 1<=e.shape[0]<=2048 or not 1<=e.shape[1]<=64 or not np.isfinite(e).all() or np.any(e<0) or np.any(e>1e6):
        raise ValueError("invalid emission costs")
    t,s=e.shape
    if len(duration_bounds)!=s or (duration_prior is not None and len(duration_prior)!=s):
        raise ValueError("state geometry")
    for lo,hi in duration_bounds:
        if type(lo)!=int or type(hi)!=int or not 1<=lo<=hi<=2048:raise ValueError("duration bounds")
    if duration_prior is not None:
        for (lo,hi),p in zip(duration_bounds,duration_prior):
            if any(type(d)!=int or not lo<=d<=hi or not math.isfinite(c) or not 0<=c<=1e6 for d,c in p.items()):
                raise ValueError("duration prior")
    if sum(x[0] for x in duration_bounds)>t or sum(x[1] for x in duration_bounds)<t:return None
    csum=np.vstack((np.zeros((1,s)),np.cumsum(e,axis=0)))
    dp=np.full((s+1,t+1),np.inf);dp[0,0]=0.
    back=np.zeros((s+1,t+1),dtype=int)
    for j,(lo,hi) in enumerate(duration_bounds):
        prior={} if duration_prior is None else duration_prior[j]
        for end in range(1,t+1):
            for d in range(lo,min(hi,end)+1):
                start=end-d
                cost=dp[j,start]+csum[end,j]-csum[start,j]+prior.get(d,0.)
                if cost<dp[j+1,end]:
                    dp[j+1,end]=cost;back[j+1,end]=d
    if not np.isfinite(dp[s,t]):return None
    end=t;segments=[]
    for j in range(s,0,-1):
        d=int(back[j,end]);segments.append({"state":j-1,"start":end-d,"end":end});end-=d
    return {"cost":float(dp[s,t]),"segments":segments[::-1],"identity":"NOT_ASSESSED"}
