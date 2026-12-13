"""Generated-only consumer of E02 relative level proposals; never transfer guide PCM."""
import numpy as np
from .r45_expression import RelativeExpression, extract
from .r46_reference_fusion import fuse_generated
from music_algorithms.r46_expression_dynamics import shape_generated,_hash

def _rms(x,k):
    z=x[k-240:k+240].astype(float)
    return float(np.sqrt(np.mean(z*z)))

def render_relative_generated(pcm,target,guides,*,clock_id,protected,strength,authorize_pair,authorize_curve,generated_dev=False):
    x=np.asarray(pcm)
    def no(reason,**kw):return x.copy(),dict(state="ABSTAIN",reason=reason,execution_authority=False,**kw)
    if generated_dev is not True:return no("GENERATED_SCOPE_REQUIRED")
    if not isinstance(pcm,np.ndarray) or x.dtype!=np.dtype("<f4") or x.ndim!=1 or not 4800<=len(x)<=1440000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:return no("GEOMETRY")
    if not isinstance(target,RelativeExpression):return no("TARGET_DESCRIPTOR")
    t=target.source
    try:
        if extract(t)!=target or t.role!="target" or t.clock_id!=clock_id or t.source_sha256!=_hash(x) or t.stop>len(x):
            return no("TARGET_BINDING")
        for k,_,r in t.frames:
            if k-240<t.start or k+240>t.stop or abs(20*np.log10(max(_rms(x,k),1e-12)/r))>.05:
                return no("TARGET_RMS_MISMATCH")
    except (ValueError,TypeError,AttributeError):return no("TARGET_BINDING")
    p=fuse_generated(target,guides,expected_target_clock=clock_id,authorize_pair=authorize_pair,strength=strength,generated_dev=True)
    if p["state"] in ("NO_REFERENCE","NO_CHANGE"):
        return x.copy(),dict(state="NO_CHANGE",reason=p["state"],execution_authority=False)
    if p["state"]!="CANDIDATE":return no("FUSION_REFUSED",fusion=p)
    centers=np.array(p["sample_centers"],dtype=int);delta=np.array(p["level_delta_db"],dtype=float)
    if np.max(np.abs(delta))<1e-6:return x.copy(),dict(state="NO_CHANGE",reason="NO_LEVEL_CONTROL",execution_authority=False)
    if np.max(np.abs(delta))>3:return no("LEVEL_OUTSIDE_BOUND")
    # Fit a sparse smooth curve strictly inside observed target support.
    # Endpoints stay dry; excessive loss of proposed detail is refused.
    ids=np.arange(0,21,2);v=delta[ids].copy();v[0]=v[-1]=0.
    knots=[(int(centers[i]),float(g)) for i,g in zip(ids,v)]
    fit=np.zeros(21)
    for m in range(len(ids)-1):
        l,r=ids[m:m+2];u=(centers[l:r+1]-centers[l])/(centers[r]-centers[l])
        fit[l:r+1]=v[m]+(v[m+1]-v[m])*u*u*(3-2*u)
    fit_error=float(np.max(np.abs(fit-delta)))
    if fit_error>.35:return no("CURVE_APPROXIMATION",error_db=fit_error)
    a,b=int(centers[0]),int(centers[-1])+1
    # Recheck actual relative level on the same target windows, using raw
    # waveform instead of trusting the descriptor's nominal gains.
    y,q=shape_generated(x,support=(a,b),knots=knots,protected=protected,clock_id=clock_id,expected_sha256=t.source_sha256,
        authorize_curve=authorize_curve,generated_dev=True)
    if q["state"]!="RENDERED_GENERATED":return no("CURVE_REFUSED",backend=q)
    before=np.array([20*np.log10(max(_rms(x,int(k)),1e-12)) for k in centers])
    after=np.array([20*np.log10(max(_rms(y,int(k)),1e-12)) for k in centers])
    want=before+delta;want-=np.median(want)
    eb=float(np.mean(np.abs(before-np.median(before)-want)))
    ea=float(np.mean(np.abs(after-np.median(after)-want)))
    drift=float(abs(np.median(after)-np.median(before)))
    if ea>=eb-.01 or drift>.25 or not np.array_equal(np.signbit(x),np.signbit(y)):
        return no("FINAL_RELATIVE_GUARD",before_db=eb,after_db=ea,baseline_drift_db=drift)
    return y,dict(state="RENDERED_GENERATED",execution_authority=False,clock_id=clock_id,
        target_sha256=t.source_sha256,guide_sha256s=p["guide_sha256s"],alignment_id=t.alignment_id,
        relative_error_before_db=eb,relative_error_after_db=ea,baseline_drift_db=drift,
        curve_approximation_db=fit_error,backend=q,pitch_control="NOT_APPLIED",
        timing_control="NOT_APPLIED",quality="NOT_ASSESSED")
