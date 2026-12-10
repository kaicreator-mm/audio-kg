"""Bounded anonymous multi-F0 set decoder, not singer identity tracking."""
import itertools
import math
import numpy as np

def _step(a,b,jump,birth):
    # At most two pitches: match any subset or pay birth/death penalties.
    best=(len(a)+len(b))*birth
    for n in range(1,min(len(a),len(b))+1):
        for aa in itertools.combinations(a,n):
            for bb in itertools.permutations(b,n):
                v=(len(a)+len(b)-2*n)*birth+sum(jump*abs(1200*math.log2(x/y)) for x,y in zip(aa,bb))
                best=min(best,v)
    return best

def candidate_states(frame):
    """Input [(Hz, signed inclusion cost)] with at most six distinct pitches."""
    if len(frame)>6:raise ValueError("too many candidates")
    f={}
    for hz,c in frame:
        if isinstance(hz,bool) or not math.isfinite(hz) or not 65<=hz<=1200 or hz in f or not math.isfinite(c) or abs(c)>100:
            raise ValueError("invalid candidate")
        f[float(hz)]=float(c)
    return [(s,sum(f[h] for h in s)) for n in (0,1,2) for s in itertools.combinations(sorted(f),n)]

def decode(frames,beam=8,jump=.002,birth=.7):
    """Approximate MAP set path using bounded beam. No calibrated posterior."""
    if not 1<=len(frames)<=2048 or type(beam)!=int or not 1<=beam<=32 or not all(math.isfinite(x) and 0<=x<=10 for x in (jump,birth)):
        raise ValueError("invalid decoder parameters")
    prev=[(0.,(),())]
    for i,frame in enumerate(frames):
        cur=[]
        for s,c in candidate_states(frame):
            v,a,path=min(prev,key=lambda q:q[0]+(_step(q[1],s,jump,birth) if i else 0))
            cur.append((v+c+(_step(a,s,jump,birth) if i else 0),s,path+(s,)))
        prev=sorted(cur,key=lambda q:(q[0],q[1]))[:beam]
    v,_,path=prev[0]
    return {"sets_hz":[list(s) for s in path],"cost":float(v),"beam":beam,
            "identity":"NOT_ASSESSED","calibration":"NONE"}

def from_activations(activations, frequencies, ratio=.25, floor=.001, limit=4):
    """Generate inclusion costs from NMF activations; relative amplitude heuristic.
    The global peak floor is an evidence gate, not calibrated voicing.
    """
    a=np.asarray(activations,dtype=float);f=np.asarray(frequencies,dtype=float)
    if a.ndim!=2 or not 1<=len(a)<=2048 or f.ndim!=1 or not 1<=len(f)<=128 or a.shape[1]!=len(f) or not np.isfinite(a).all() or np.any(a<0) or not np.isfinite(f).all() or np.any((f<65)|(f>1200)) or len(np.unique(f))!=len(f) or not 0<ratio<1 or not 0<=floor<1 or type(limit)!=int or not 1<=limit<=6:
        raise ValueError("invalid activations or parameters")
    peak=float(a.max());frames=[]
    for row in a:
        m=float(row.max())
        if m<=peak*floor or m==0:frames.append([]);continue
        idx=np.argsort(-row,kind="stable")[:limit]
        frames.append([(float(f[j]),float(math.log(ratio/max(row[j]/m,1e-12)))) for j in idx if row[j]>0])
    return frames

def framewise(frames, cardinality=True):
    if cardinality:
        return [list(min(candidate_states(f),key=lambda q:(q[1],q[0]))[0]) for f in frames]
    return [sorted(h for h,c in sorted(f,key=lambda q:q[1])[:2]) for f in frames]
