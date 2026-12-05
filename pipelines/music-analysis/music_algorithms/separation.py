"""R01I evaluation primitives; no separator invocation or production authority.

All arrays are aligned source-clock frames x channels, float PCM with common
linear units. Reference metrics require independently known clean stems.
Without reference only the mixture reconstruction diagnostic is available.
"""
import numpy as np

ROLES=("vocals","bass","drums","other")
def _array(a):
    x=np.asarray(a,dtype=np.float64)
    if x.ndim!=2 or not 1<=x.shape[1]<=2 or not 1<=x.shape[0]<=5_760_000 or not np.isfinite(x).all():
        raise ValueError("aligned finite PCM frames/channels required")
    return x
def _power(x):return float(np.sum(x*x))
def _ratio(a,b):
    if a<=0 or b<=0:return None
    return float(10*np.log10(a/b))
def si_sdr(reference,estimate):
    """Mean-removed scale invariant score, explicit zero/perfect states.
    One global projection over channels; not stereo-image accuracy."""
    r,e=_array(reference),_array(estimate)
    if r.shape!=e.shape:raise ValueError("reference geometry")
    r=r-r.mean(axis=0);e=e-e.mean(axis=0)
    rp,ep=_power(r),_power(e)
    if rp<=1e-20:return {"state":"SILENT_REFERENCE","db":None}
    if ep<=1e-20:return {"state":"SILENT_ESTIMATE","db":None}
    projection=float(np.sum(r*e))/rp*r
    signal,noise=_power(projection),_power(e-projection)
    if signal<=ep*1e-20:return {"state":"NO_PROJECTION","db":None}
    if noise<=ep*1e-20:return {"state":"PERFECT_SCALE_MATCH","db":None}
    return {"state":"MEASURED","db":_ratio(signal,noise)}
def evaluate(mix,estimated,reference=None):
    """Exact four roles. Reconstruction alone never grants a quality claim."""
    x=_array(mix)
    if set(estimated)!=set(ROLES):raise ValueError("four roles required")
    e={k:_array(estimated[k]) for k in ROLES}
    if any(z.shape!=x.shape for z in e.values()):raise ValueError("estimate geometry")
    total=sum(e.values());residual=_power(x-total);mix_energy=_power(x)
    out={"reconstruction":{"residual_energy":residual,"mix_energy":mix_energy,
             "relative_residual":residual/mix_energy if mix_energy>1e-20 else None},
         "reference_state":"NOT_ASSESSED","stems":{},"acceptedClaims":0}
    if reference is None:return out
    if set(reference)!=set(ROLES):raise ValueError("four reference roles required")
    refs={k:_array(reference[k]) for k in ROLES}
    if any(z.shape!=x.shape for z in refs.values()):raise ValueError("reference geometry")
    if _power(x-sum(refs.values()))>max(1e-20,1e-10*mix_energy):raise ValueError("reference mixture drift")
    out["reference_state"]="REFERENCE_SUPPLIED"
    for k in ROLES:
        rp=_power(refs[k]);ep=_power(e[k])
        out["stems"][k]={"si_sdr":si_sdr(refs[k],e[k]),"reference_energy":rp,
                         "estimate_energy":ep,
                         "silent_reference_leakage_ratio":ep/mix_energy if rp<=1e-20 and mix_energy>1e-20 else None}
    return out
