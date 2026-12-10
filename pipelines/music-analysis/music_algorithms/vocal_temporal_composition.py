"""D02 explicit time-map continuation of an admitted retained pitch/envelope candidate.
Caller owns actual source, lineage, rights and quality admission; no generic scheduler.
"""
import hashlib,json
import numpy as np
from .vocal_production_dsp import _pcm
from .vocal_local_timing import edit_local_timing

def digest(x):return hashlib.sha256(x.tobytes()).hexdigest()
def map_digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def execute_timing(pcm, reference=None, *, expected_input_sha256=None, expected_reference_sha256=None, parent_receipt=None, explicit_dev=False):
    x=_pcm(pcm); pin=digest(x)
    def stop(state,reason=None):
        return x.copy(),dict(state=state,reason=reason,input_sha256=pin,output_sha256=pin,frames=len(x),time_map="IDENTITY",publishable_candidate=False)
    if explicit_dev is not True:return stop("NO_CHANGE")
    try:
        r=_pcm(reference)
        if r.shape!=x.shape or pin!=expected_input_sha256 or digest(r)!=expected_reference_sha256:
            return stop("REJECTED","stale input or reference")
        p=parent_receipt
        if not isinstance(p,dict) or p.get("route")!="DEV_REFERENCE_ENVELOPE_COMPENSATION" or p.get("output_sha256")!=pin or p.get("reference_sha256")!=expected_reference_sha256 or p.get("frames")!=len(x):
            return stop("REJECTED","parent lineage or geometry")
        a,b=p["start"],p["stop"]
        if type(a) is not int or type(b) is not int:raise ValueError("native sample interval")
        s=(a+b)//2;d=s+1920
        y,q=edit_local_timing(x,s,d,a,b,explicit_dev=True)
        if len(y)!=len(x) or q["input_sha256"]!=pin or q["output_sha256"]!=digest(y) or digest(x)!=pin:
            raise ValueError("timing receipt or geometry")
        if not np.array_equal(y[:a],x[:a]) or not np.array_equal(y[b:],x[b:]) or y[a]!=x[a] or y[b-1]!=x[b-1]:
            raise ValueError("local support")
        mp=dict(kind="NOMINAL_PIECEWISE_LINEAR",source_anchors=[a,s,b],output_anchors=[a,d,b],outside="IDENTITY",frames=len(x),input_sha256=pin,output_sha256=digest(y),reference_sha256=expected_reference_sha256,acoustic_event_truth="NOT_ASSESSED")
        return y,dict(state="RENDERED_DEV_CANDIDATE",input_sha256=pin,output_sha256=digest(y),reference_sha256=expected_reference_sha256,parent_receipt_sha256=map_digest(p),frames=len(x),time_map=mp,time_map_sha256=map_digest(mp),old_clock_reference="INVALIDATED_FOR_UNMAPPED_CONSUMPTION",receipt=q,publishable_candidate=False)
    except Exception as e:
        return stop("ROLLED_BACK",type(e).__name__+": "+str(e))

def mapped_positions(positions, receipt, *, output_sha256, reference_sha256, time_map_sha256, direction="output_to_source"):
    """Nominal map only. Fresh output-clock + map + bound source reference required."""
    if receipt.get("state")!="RENDERED_DEV_CANDIDATE" or receipt.get("output_sha256")!=output_sha256 or receipt.get("reference_sha256")!=reference_sha256 or receipt.get("time_map_sha256")!=time_map_sha256:
        raise ValueError("stale clock/reference binding")
    m=receipt["time_map"]
    if map_digest(m)!=time_map_sha256 or m["output_sha256"]!=output_sha256 or m["reference_sha256"]!=reference_sha256 or m["input_sha256"]!=receipt["input_sha256"]:
        raise ValueError("map integrity")
    a=np.asarray(positions,dtype=float)
    if not np.isfinite(a).all() or np.any(a<0) or np.any(a>m["frames"]):raise ValueError("positions")
    if direction=="output_to_source":f,t=m["output_anchors"],m["source_anchors"]
    elif direction=="source_to_output":f,t=m["source_anchors"],m["output_anchors"]
    else:raise ValueError("direction")
    return np.where((a>=f[0])&(a<=f[-1]),np.interp(a,f,t),a)
