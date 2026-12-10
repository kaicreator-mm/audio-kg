"""K-best pitch-contour paths with an explicit null state.

Costs are uncalibrated negative-log potentials, not posterior probabilities.
One contour per hypothesis, not simultaneous singer tracking.
"""
import math

def decode(frames, k=4, jump_cost=0.004, switch_cost=1.0):
    """Each frame is [(frequency_hz_or_None, nonnegative_cost), ...].
    Returns up to k distinct paths, lowest cost first; no interpolation.
    """
    if not 1<=len(frames)<=2048 or type(k)!=int or not 1<=k<=16 or not all(math.isfinite(x) and 0<=x<=10 for x in (jump_cost,switch_cost)):
        raise ValueError("invalid bounded decoder parameters")
    prev={}
    for i,frame in enumerate(frames):
        if not 1<=len(frame)<=16:raise ValueError("candidate count")
        seen=set();cur={}
        for f,c in frame:
            if f is not None and (not math.isfinite(f) or not 65<=f<=1200):raise ValueError("pitch")
            if f in seen or not math.isfinite(c) or not 0<=c<=1e6:raise ValueError("duplicate or invalid cost")
            seen.add(f)
            if i==0:cur[f]=[(float(c),(f,))];continue
            pool=[]
            for g,paths in prev.items():
                d=(0. if f is None and g is None else switch_cost if f is None or g is None
                   else jump_cost*abs(1200*math.log2(f/g)))
                pool.extend((s+d+c,path+(f,)) for s,path in paths)
            cur[f]=sorted(pool,key=lambda x:x[0])[:k]
        prev=cur
    ranked=sorted((v for a in prev.values() for v in a),key=lambda x:x[0])[:k]
    return {"hypotheses":[{"cost":float(s),"pitch_hz":list(path)} for s,path in ranked],
            "cost_margin":float(ranked[1][0]-ranked[0][0]) if len(ranked)>1 else None,
            "identity":"NOT_ASSESSED","calibration":"NONE"}
