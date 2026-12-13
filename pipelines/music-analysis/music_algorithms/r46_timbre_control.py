"""Generated-only local timbre correction; no cross-singer identity transfer."""
import hashlib
import numpy as np
from .r46_pitch_adaptive import _env,_measure,_envelope_correct

def _valid(x):
    return isinstance(x,np.ndarray) and x.dtype==np.dtype("<f4") and x.ndim==1 and 4800<=len(x)<=1440000 and np.isfinite(x).all() and np.max(np.abs(x))<=1

def _hash(x):
    return hashlib.sha256(x.tobytes()).hexdigest()

def restore_generated(pcm,reference,*,support,protected=(),strength=1.,clock_id,expected_hashes,authorize_pair,generated_dev=False):
    """Only aligned same-source generated reference, with explicit external binding."""
    x=np.asarray(pcm)
    def no(reason,**kw):
        return x.copy(),dict(state="ABSTAIN",reason=reason,execution_authority=False,**kw)
    if generated_dev is not True:return no("GENERATED_SCOPE_REQUIRED")
    if not _valid(pcm) or not _valid(reference) or x.shape!=reference.shape:return no("GEOMETRY")
    if not isinstance(clock_id,str) or not 0<len(clock_id)<=256:return no("CLOCK")
    hashes=(_hash(x),_hash(reference))
    if not isinstance(expected_hashes,(tuple,list)) or tuple(expected_hashes)!=hashes:return no("SOURCE_BINDING")
    def span(v):
        return isinstance(v,(tuple,list)) and len(v)==2 and all(type(i) is int for i in v) and 0<=v[0]<v[1]<=len(x)
    if not span(support) or not isinstance(protected,(tuple,list)) or not all(span(v) for v in protected):return no("SUPPORT")
    a,b=support
    if not 12000<=b-a<=144000:return no("SUPPORT")
    if any(a<j and i<b for i,j in protected):return no("PROTECTED")
    if type(strength) not in (float,int) or not np.isfinite(strength) or not 0<=strength<=1:return no("STRENGTH")
    try:allowed=callable(authorize_pair) and authorize_pair(hashes,clock_id,(a,b),"SAME_SOURCE_GENERATED") is True
    except Exception:allowed=False
    if not allowed:return no("PAIR_AUTHORITY")
    if strength==0 or np.array_equal(x[a:b],reference[a:b]):
        return x.copy(),dict(state="NO_CHANGE",execution_authority=False)
    orig=x[a:b].astype(float);ref=reference[a:b].astype(float)
    # Reject silent and mismatched fundamental-dominant frames using shared
    # E03 F0 challenger, rather than transferring a different note.
    from .r46_pitch_observe import _frame_pitch
    starts=range(0,len(orig)-2048+1,1024)
    for i in starts:
        p=_frame_pitch(orig[i:i+2048]);q=_frame_pitch(ref[i:i+2048])
        if p is None or q is None or abs(1200*np.log2(p[0]/q[0]))>35:
            return no("REFERENCE_F0_OR_ACTIVITY_CONFLICT",frame=a+i)
    fixed,maxgain=_envelope_correct(ref,orig)
    # Bounded local dry/wet and zero-valued endpoints.
    fade=960;g=np.ones(b-a)*strength
    edge=.5-.5*np.cos(np.pi*np.arange(fade)/(fade-1))
    g[:fade]*=edge;g[-fade:]*=edge[::-1]
    y=x.copy();y[a:b]=((1-g)*orig+g*fixed).astype("<f4")
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:return no("PEAK")
    # Measure final output including crossfade and adjacent frames.
    frames=list(range(max(0,a-1024),min(len(x)-2048,b)+1,512))
    before=[];after=[];drift=[]
    for i in frames:
        s=x[i:i+2048];r=reference[i:i+2048];z=y[i:i+2048]
        if min(np.sqrt(np.mean(s.astype(float)**2)),np.sqrt(np.mean(r.astype(float)**2)))<.005:return no("FINAL_ACTIVITY_UNKNOWN")
        before.append(_measure(r,s));after.append(_measure(r,z));drift.append(_measure(s,z))
    if not before or np.mean(after)>=np.mean(before)-.01 or max(after)>max(before)+1e-6 or max(drift)>3:
        return no("FINAL_ENVELOPE_GUARD",before_mean=float(np.mean(before)),after_mean=float(np.mean(after)))
    return y,dict(state="RENDERED_GENERATED",execution_authority=False,clock_id=clock_id,
                  input_hashes=hashes,output_sha256=_hash(y),support=[a,b],max_eq_gain_db=maxgain,
                  mean_before_db=float(np.mean(before)),mean_after_db=float(np.mean(after)),
                  worst_before_db=max(before),worst_after_db=max(after),max_source_drift_db=max(drift),
                  identity="NOT_ASSESSED",formant="SPECTRAL_ENVELOPE_PROXY_ONLY")
