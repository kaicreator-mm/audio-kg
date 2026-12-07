"""R4 conditional HPSS invocation. Core is independent of audio implementation."""
from v02_candidate_fusion import fuse,need
from v02_cost_policy import RAW,ALL,compare

def semantic(rows):
    """Exact state/label piecewise function, ignoring redundant cuts."""
    out=[]
    for r in rows:
        a,b,s,v=(r[k] for k in ("start_frame","end_frame","state","label"))
        if out and out[-1]["end_frame"]==a and (out[-1]["state"],out[-1]["label"])==(s,v):
            out[-1]["end_frame"]=b
        else:out.append(dict(start_frame=a,end_frame=b,state=s,label=v))
    return out

def execute(raw,lo,hi,enhance):
    need(set(raw)==set(RAW) and callable(enhance),"exact raw routes")
    x=fuse(raw,lo,hi)
    gap=x["state_frames"].get("ABSTAIN",0)
    if gap==0:
        return dict(selected=False,enhanced=None,rows=semantic(x["rows"]),candidate_frames=x["candidate_frames"],raw_gap_frames=0,supplemental_contradiction_frames=None)
    y=enhance()
    need(set(y)==set(ALL)-set(RAW),"exact enhancement routes")
    z=compare({**raw,**y},lo,hi,selected=True)
    return dict(selected=True,enhanced=y,rows=semantic(z["rows"]),candidate_frames=z["guarded_candidate_frames"],raw_gap_frames=gap,supplemental_contradiction_frames=z["supplemental_contradiction_frames"])
