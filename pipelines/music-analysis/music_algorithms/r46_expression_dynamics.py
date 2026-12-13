"""Explicit generated phrase dynamics. No emotional inference or real edit authority."""
import hashlib
import numpy as np
from .vocal_production_l1 import meter

RATE=48000
def _hash(x):return hashlib.sha256(x.tobytes()).hexdigest()

def shape_generated(pcm,*,support,knots,protected,clock_id,expected_sha256,authorize_curve,generated_dev=False):
    x=np.asarray(pcm)
    def no(reason,**kw):
        return x.copy(),dict(state="ABSTAIN",reason=reason,execution_authority=False,**kw)
    if generated_dev is not True:return no("GENERATED_SCOPE_REQUIRED")
    if not isinstance(pcm,np.ndarray) or x.dtype!=np.dtype("<f4") or x.ndim!=1 or not 4800<=len(x)<=1440000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        return no("GEOMETRY")
    if not isinstance(clock_id,str) or not 0<len(clock_id)<=256 or expected_sha256!=_hash(x):return no("SOURCE_OR_CLOCK")
    def span(v):
        return isinstance(v,(list,tuple)) and len(v)==2 and all(type(i) is int for i in v) and 0<=v[0]<v[1]<=len(x)
    if not span(support) or not isinstance(protected,(list,tuple)) or not all(span(v) for v in protected):return no("SUPPORT_OR_PROTECTION")
    a,b=support
    if not 12000<=b-a<=144000:return no("SUPPORT")
    if not isinstance(knots,(list,tuple)) or not 2<=len(knots)<=64:return no("EXPLICIT_INTENT_REQUIRED")
    if any(not isinstance(p,(list,tuple)) or len(p)!=2 or type(p[0]) is not int or type(p[1]) not in (int,float) or not np.isfinite(p[1]) or abs(p[1])>3 for p in knots):return no("CURVE_BOUNDS")
    if knots[0]!=(a,0) and list(knots[0])!=[a,0]:return no("ENDPOINTS")
    if list(knots[-1])!=[b-1,0]:return no("ENDPOINTS")
    for (i,u),(j,v) in zip(knots,knots[1:]):
        if j-i<2400 or 1.5*abs(v-u)*RATE/(j-i)>24:return no("CURVE_SLEW")
    binding=dict(scope="GENERATED_ONLY",source_sha256=expected_sha256,clock_id=clock_id,support=(a,b),
                 knots=tuple(tuple(v) for v in knots),protected=tuple(tuple(v) for v in protected))
    try:ok=callable(authorize_curve) and authorize_curve(binding) is True
    except Exception:ok=False
    if not ok:return no("AUTHORITY")
    db=np.zeros(b-a)
    # Cubic smoothstep has zero endpoint slope at every knot.
    for (i,u),(j,v) in zip(knots,knots[1:]):
        t=np.arange(j-i+1,dtype=float)/(j-i)
        db[i-a:j-a+1]=u+(v-u)*t*t*(3-2*t)
    for i,j in protected:
        l,r=max(i,a),min(j,b)
        if l<r and np.any(db[l-a:r-a]!=0):return no("PROTECTED_CURVE_CONFLICT")
    if not np.any(db):return x.copy(),dict(state="NO_CHANGE",execution_authority=False)
    y=x.copy();y[a:b]=(x[a:b].astype(float)*10**(db/20)).astype("<f4")
    if not np.isfinite(y).all() or meter(y)>1:return no("FINAL_PEAK")
    if x[:a].tobytes()!=y[:a].tobytes() or x[b:].tobytes()!=y[b:].tobytes() or any(x[i:j].tobytes()!=y[i:j].tobytes() for i,j in protected):return no("PROTECTION")
    # Independently evaluate actual waveform power ratios in 20 ms windows.
    errors=[];observed=[]
    for i in range(0,len(db)-959,960):
        s=x[a+i:a+i+960].astype(float);z=y[a+i:a+i+960].astype(float)
        e=float(s@s)
        if e<=1e-8:continue
        measured=float(10*np.log10((z@z)/e));want=float(10*np.log10(np.sum(s*s*10**(db[i:i+960]/10))/e))
        errors.append(abs(measured-want));observed.append(measured)
    if not errors or max(errors)>.02:return no("FINAL_DYNAMICS_GUARD")
    return y,dict(state="RENDERED_GENERATED",execution_authority=False,clock_id=clock_id,support=[a,b],
        max_gain_db=float(db.max()),min_gain_db=float(db.min()),max_slew_db_per_sec=float(np.max(np.abs(np.diff(db)))*RATE),
        max_window_error_db=max(errors),observed_window_gain_db=[min(observed),max(observed)],
        oversampled_peak=meter(y),output_sha256=_hash(y),emotion="NOT_ASSESSED",loudness="NOT_ASSESSED")
