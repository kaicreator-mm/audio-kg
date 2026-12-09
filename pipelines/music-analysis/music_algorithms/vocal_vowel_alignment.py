"""Ordered vowel-context alignment over explicit feature cells, not recognition."""
import numpy as np
from .vocal_vowel_context import LABELS,costs
from .vocal_duration_alignment import align

def infer(features,model,sequence,bounds):
    x=np.asarray(features,dtype=float)
    if x.ndim!=2 or not 1<=len(x)<=2048 or not np.isfinite(x).all():raise ValueError("feature cells")
    if not 1<=len(sequence)<=64 or any(k not in LABELS for k in sequence) or any(a==b for a,b in zip(sequence,sequence[1:])):raise ValueError("distinct adjacent vowel contexts required")
    d=costs(x,model)
    if d.shape!=(len(x),len(LABELS)) or not np.isfinite(d).all():raise ValueError("emissions")
    free=np.argmin(d,axis=1);free_cost=float(d.min(axis=1).sum())
    indices=[LABELS.index(k) for k in sequence]
    out=align(d[:,indices],bounds)
    if out is None:return {"state":"INFEASIBLE","free_cost":free_cost}
    cells=[None]*len(x)
    for z in out["segments"]:
        for i in range(z["start"],z["end"]):cells[i]=sequence[z["state"]]
    if any(v is None for v in cells):raise ValueError("partition")
    # No probabilistic interpretation of squared distances.
    return {"state":"CONDITIONAL_CANDIDATE","cells":cells,"segments":out["segments"],
            "free_cells":[LABELS[int(k)] for k in free],"free_cost":free_cost,
            "cost":out["cost"],"excess_cost_per_cell":max(0.,(out["cost"]-free_cost)/len(x)),
            "identity":"NOT_ASSESSED","confidence_calibrated":False}

def evaluate_cells(truth,sequence,pred):
    if len(truth)!=len(pred) or not truth:raise ValueError("cell geometry")
    def runs(q):
        a=[0]+[i for i in range(1,len(q)) if q[i]!=q[i-1]]
        return [q[i] for i in a],a[1:]
    labels,t=runs(truth);p,b=runs(pred)
    if labels!=list(sequence):raise ValueError("reference sequence")
    return {"correct_cells":sum(a==b for a,b in zip(truth,pred)),"cells":len(truth),
            "ordinal_boundaries_available":p==labels,
            "boundary_errors_cells":[abs(a-z) for a,z in zip(t,b)] if p==labels else None,
            "reference_boundaries":len(t)}
