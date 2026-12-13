"""Joint adjacent-region correction, retaining intended reference contrast.
Generated engineering only; no physiological register or identity inference.
"""
import numpy as np
from .r46_timbre_control import restore_generated,_valid,_hash
from .vocal_production_l1 import meter

def _balance(z):
    # Independent FFT energy ratio, not the cepstral objective of the renderer.
    p=np.abs(np.fft.rfft(z.astype(float)*np.hanning(len(z))))**2
    f=np.fft.rfftfreq(len(z),1/48000)
    low=float(p[(f>=150)&(f<450)].sum())
    high=float(p[(f>=500)&(f<1500)].sum())
    if min(low,high)<1e-8:return None
    return float(10*np.log10(high/low))

def _profile(x,k):
    return [_balance(x[i:i+2048]) for i in (k-6144,k-4096,k-2048,k,k+2048,k+4096)]

def _contrast(v):
    return float(np.mean(v[3:])-np.mean(v[:3]))

def smooth_generated(pcm,reference,*,regions,protected=(),strength=1.,clock_id,expected_hashes,authorize_transition,generated_dev=False):
    x=np.asarray(pcm)
    def no(reason,**kw):return x.copy(),dict(state="ABSTAIN",reason=reason,execution_authority=False,**kw)
    if generated_dev is not True:return no("GENERATED_SCOPE_REQUIRED")
    if not _valid(pcm) or not _valid(reference) or x.shape!=reference.shape:return no("GEOMETRY")
    if not isinstance(clock_id,str) or not 0<len(clock_id)<=256:return no("CLOCK")
    hashes=(_hash(x),_hash(reference))
    if not isinstance(expected_hashes,(tuple,list)) or tuple(expected_hashes)!=hashes:return no("SOURCE_BINDING")
    def span(v):
        return isinstance(v,(list,tuple)) and len(v)==2 and all(type(i) is int for i in v) and 0<=v[0]<v[1]<=len(x)
    if not isinstance(regions,(list,tuple)) or len(regions)!=2 or not all(span(v) for v in regions):return no("REGIONS")
    (a,k),(j,b)=regions
    if j!=k or min(k-a,b-k)<12000 or b-a>144000:return no("ADJACENT_SUPPORT_REQUIRED")
    if not isinstance(protected,(list,tuple)) or not all(span(v) for v in protected):return no("PROTECTION")
    if any(a<v and u<b for u,v in protected):return no("PROTECTED")
    if type(strength) not in (float,int) or not np.isfinite(strength) or not 0<=strength<=1:return no("STRENGTH")
    binding=dict(hashes=hashes,clock_id=clock_id,regions=((a,k),(k,b)),protected=tuple(tuple(v) for v in protected),
                 strength=strength,scope="SAME_SOURCE_GENERATED_TRANSITION")
    try:ok=callable(authorize_transition) and authorize_transition(binding) is True
    except Exception:ok=False
    if not ok:return no("AUTHORITY")
    if strength==0 or np.array_equal(x[a:b],reference[a:b]):return x.copy(),dict(state="NO_CHANGE",execution_authority=False)
    p,r=_profile(x,k),_profile(reference,k)
    if any(v is None for v in p+r):return no("BAND_SUPPORT_UNKNOWN")
    target=_contrast(r);before=abs(_contrast(p)-target)
    if before<.25:return no("NO_QUALIFIED_TRANSITION_DEFECT")
    # One continuous WOLA pass across both regions; do not independently
    # normalize or crossfade two separately edited waveforms at the seam.
    y,receipt=restore_generated(x,reference,support=(a,b),protected=protected,strength=strength,
        clock_id=clock_id,expected_hashes=hashes,generated_dev=True,
        authorize_pair=lambda h,c,s,role:(h,c,s,role)==(hashes,clock_id,(a,b),"SAME_SOURCE_GENERATED"))
    if receipt["state"]!="RENDERED_GENERATED":return no("JOINT_RENDER_REFUSED",backend=receipt)
    z=_profile(y,k)
    if any(v is None for v in z):return no("FINAL_BAND_SUPPORT")
    after=abs(_contrast(z)-target)
    local_before=float(np.mean(np.abs(np.array(p)-r)))
    local_after=float(np.mean(np.abs(np.array(z)-r)))
    if after>=before-.05 or local_after>=local_before or meter(y)>1:
        return no("FINAL_TRANSITION_GUARD",before_db=before,after_db=after)
    if x[:a].tobytes()!=y[:a].tobytes() or x[b:].tobytes()!=y[b:].tobytes() or x[a]!=y[a] or x[b-1]!=y[b-1]:
        return no("BOUNDARY")
    return y,dict(state="RENDERED_GENERATED",execution_authority=False,clock_id=clock_id,
        support=[a,b],boundary=k,reference_contrast_db=target,source_contrast_db=_contrast(p),
        output_contrast_db=_contrast(z),contrast_error_before_db=before,contrast_error_after_db=after,
        local_band_error_before_db=local_before,local_band_error_after_db=local_after,
        oversampled_peak=meter(y),backend=receipt,output_sha256=_hash(y),
        register_identity="NOT_ASSESSED")
