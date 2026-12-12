"""Same-law uncached fit, for measured comparison only."""
import numpy as np
from alternatives import _audio,_scalar,_runs,_copy,Result

def uncached_declip(x, ceiling=.8):
    """Fit a quadratic to four intact samples on each side of each known
    flat-top run; preserve sign and clipping inequality. Atomic refusal."""
    x=_audio(x); ceiling=_scalar(ceiling,.2,.95)
    if np.max(np.abs(x))>ceiling+2e-6: return _copy(x,'CEILING_MISMATCH','ABSTAIN')
    mask=np.abs(x)>=ceiling-2e-6; runs=_runs(mask)
    if not runs: return _copy(x,'NO_MASK')
    if mask.mean()>.2 or len(runs)>4096: return _copy(x,'MASK_SUPPORT','ABSTAIN')
    y=x.copy(); cached={}
    for a,b in runs:
        m=b-a
        if m>32 or a<4 or b+4>len(x) or mask[a-4:a].any() or mask[b:b+4].any() or np.any(np.sign(x[a:b])!=np.sign(x[a])): return _copy(x,'MASK_SUPPORT','ABSTAIN')
        # Cache only the geometry-dependent fit/prediction operator, not audio.
        if True:
            t=np.r_[np.arange(-4,0),np.arange(m,m+4)]/max(m,4)
            u=np.arange(m)/max(m,4)
            cached[m]=np.column_stack((np.ones(m),u,u*u))@np.linalg.pinv(np.column_stack((np.ones(8),t,t*t)))
        s=float(np.sign(x[a])); pred=cached[m]@np.r_[x[a-4:a],x[b:b+4]].astype(float)
        if np.any(s*pred<ceiling-.015): return _copy(x,'INCONSISTENT_CONTEXT','ABSTAIN')
        pred=s*np.maximum(s*pred,ceiling)
        if not np.isfinite(pred).all() or np.max(np.abs(pred))>1: return _copy(x,'OUTPUT_RANGE','ABSTAIN')
        y[a:b]=pred.astype(np.float32)
    return Result(y,'RENDERED','OK')
