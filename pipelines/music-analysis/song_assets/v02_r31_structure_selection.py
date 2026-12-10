"""Reuse retained structural candidates for bounded sampling, not section truth."""
from bisect import bisect_right
import math
def select(candidates,clock,structure):
    r=clock["sample_rate_hz"];n=clock["frame_count"]
    if not candidates or len(candidates)<2:raise ValueError("insufficient windows")
    if structure["clock"]!={"sample_rate_hz":r,"frame_count":n,"source_channels":clock["source_channels"]}:raise ValueError("structure clock")
    if structure["acceptedClaims"]!=0 or structure["canonical_sections"]!="NOT_RUN":raise ValueError("candidate only")
    bounds=[]
    for g in structure["boundary_groups"]:
        if g["state"]=="TWO_ROUTE_AGREEMENT_NOT_TRUTH":
            v=g["novelty"]["frame"]
            if not isinstance(v,int) or not 0<v<n:raise ValueError("boundary geometry")
            bounds.append(v)
    bounds=sorted(set(bounds))
    def block(x):return bisect_right(bounds,(x[1]+x[2])//2)
    high=min(candidates,key=lambda x:(-x[0],x[1]))
    low=min((x for x in candidates if x!=high),key=lambda x:(x[0],x[1]))
    # Preserve the high-activity reference; require >=20% duration or16s start separation.
    far=[x for x in candidates if x!=high and abs(x[1]-high[1])>=max(16*r,math.ceil(n/5))]
    distinct=[x for x in far if block(x)!=block(high)] if bounds else []
    pool=distinct or far
    selected=min(pool,key=lambda x:(x[0],x[1])) if pool else low
    reason="STRUCTURAL_CANDIDATE_AND_TEMPORAL" if distinct else "TEMPORAL_ONLY" if far else "BASELINE_FALLBACK"
    def row(name,x):
        return {"native_frames":[x[1],x[2]],"activity_ratio":x[0],"selection":name,"candidate_region":block(x) if bounds else None}
    return {"baseline":[row("LOW_ESTIMATED_ACTIVITY",low),row("HIGH_ESTIMATED_ACTIVITY",high)],"selected":[row("LOW_ESTIMATED_ACTIVITY",selected),row("HIGH_ESTIMATED_ACTIVITY",high)],"reason":reason,"agreed_candidate_boundaries":bounds,"source_identity":"NOT_ASSESSED"}
