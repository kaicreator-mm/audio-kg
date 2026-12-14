"""Bounded explicit local nonuniform microtiming; generated engineering only."""
import hashlib,json
import numpy as np
from .r44_candidates.p03_anchored_wsola.anchored_wsola import gap

def digest(x):return hashlib.sha256(x.tobytes()).hexdigest()
def generated_clock(x,rate):
    """Zero-origin generated mono clock; does not qualify real decoded media."""
    v=dict(scope='GENERATED_MONO_ZERO_ORIGIN',pcm_sha256=digest(x),rate=rate,frames=len(x),channels=1,format='f32le')
    return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def render_generated(x,*,rate,clock_id,expected_sha256,support,anchors,protected=(),authorize=None,generated_dev=False,route='WSOLA'):
    def no(reason,**kw):return x.copy(),dict(state='ABSTAIN',reason=reason,execution_authority=False,**kw)
    if generated_dev is not True:return no('GENERATED_SCOPE')
    if route not in ('WSOLA','PV'):return no('ROUTE')
    if type(rate) is not int or rate!=48000:return no('SAMPLE_RATE')
    if not isinstance(x,np.ndarray) or x.dtype!=np.dtype('<f4') or x.ndim!=1 or not 24000<=len(x)<=1440000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:return no('GEOMETRY')
    if digest(x)!=expected_sha256:return no('SOURCE_BINDING')
    if clock_id!=generated_clock(x,rate):return no('CLOCK_BINDING')
    if not isinstance(support,(tuple,list)) or len(support)!=2 or any(type(i) is not int for i in support):return no('SUPPORT')
    a,b=support
    if not 0<=a<b<=len(x) or not 24000<=b-a<=144000:return no('SUPPORT')
    if not isinstance(protected,(list,tuple)) or not all(isinstance(s,(tuple,list)) and len(s)==2 and all(type(i) is int for i in s) and 0<=s[0]<s[1]<=len(x) for s in protected):return no('PROTECTION')
    # An explicit approved event pair describes timing, not phoneme or beat truth.
    if not isinstance(anchors,(list,tuple)) or not 1<=len(anchors)<=4:return no('UNKNOWN_ANCHORS')
    if not all(isinstance(q,(list,tuple)) and len(q)==2 and all(type(i) is int for i in q) for q in anchors):return no('ANCHOR_GEOMETRY')
    src,dst=map(list,zip(*anchors));h=480
    if any(abs(s-t)>1920 for s,t in anchors) or any(not a+h<=k<b-h for k in src+dst) or any(v!=sorted(set(v)) for v in (src,dst)):return no('ANCHOR_GEOMETRY')
    if any(max(a,i)<min(b,j) for i,j in protected):return no('PROTECTED_SUPPORT')
    if src==dst:return x.copy(),dict(state='NO_CHANGE',reason='NEUTRAL',execution_authority=False)
    gaps=[];l=r=a
    for s,t in zip(src+[b+h],dst+[b+h]):
        gaps.append((l,s-h,r,t-h));l=s+h+1;r=t+h+1
    if any(min(j-i,v-u)<4800 or not .8<=(v-u)/(j-i)<=1.25 for i,j,u,v in gaps):return no('GAP_SUPPORT')
    if any(j-i!=v-u and np.max(np.abs(np.diff(x[i:j].astype(float))))>.35 for i,j,u,v in gaps):return no('UNMARKED_ABRUPT_EVENT')
    request=dict(source_sha256=expected_sha256,clock_id=clock_id,rate=rate,support=[a,b],anchors=[list(z) for z in anchors],protected=[list(z) for z in protected],scope='GENERATED_ONLY',route=route)
    try:ok=callable(authorize) and authorize(request) is True
    except Exception:ok=False
    if not ok:return no('AUTHORITY')
    y=x.copy();fade=240;w=.5-.5*np.cos(np.linspace(0,np.pi,fade))
    for i,j,u,v in gaps:
        if route=='PV':
            if j-i<12000:return no('PV_GAP_SUPPORT')
            from .r44_candidates.p02_p03.algorithms import phase_vocoder
            rr=phase_vocoder(x[i:j],(v-u)/(j-i))
            z=rr.audio.copy() if rr.status!='ABSTAIN' and len(rr.audio)==v-u else None
        else:z=gap(x[i:j],v-u)
        if z is None:return no('GAP_RENDER')
        z[:fade]=(x[i:i+fade]*(1-w)+z[:fade]*w).astype('<f4')
        z[-fade:]=(z[-fade:]*(1-w)+x[j-fade:j]*w).astype('<f4')
        y[u:v]=z
    for s,t in anchors:y[t-h:t+h+1]=x[s-h:s+h+1]
    if not np.isfinite(y).all() or np.max(np.abs(y))>1 or y.shape!=x.shape:return no('OUTPUT_GEOMETRY')
    if y[:a].tobytes()!=x[:a].tobytes() or y[b:].tobytes()!=x[b:].tobytes() or y[a]!=x[a] or y[b-1]!=x[b-1]:return no('OUTSIDE_OR_SEAM')
    if not all(y[t-h-1:t+h+2].tobytes()==x[s-h-1:s+h+2].tobytes() for s,t in anchors):return no('CORE_OR_SEAM')
    # Independent transient peak localization: compare each exact core's absolute maximum
    # against intended destination. No claims about unmarked smooth events.
    shifts=[]
    for s,t in anchors:
        p=int(np.argmax(np.abs(x[s-h:s+h+1])));q=int(np.argmax(np.abs(y[t-h:t+h+1])))
        shifts.append(q-p)
    if any(shifts):return no('TRANSIENT_OFFSET')
    from scipy.signal import resample_poly
    peak=float(np.max(np.abs(resample_poly(y.astype(float),4,1,window=('kaiser',8)))))
    if peak>1:return no('PEAK_PROXY')
    return y,dict(state='RENDERED_GENERATED',execution_authority=False,clock_id=clock_id,rate=rate,source_sha256=expected_sha256,output_sha256=digest(y),support=[a,b],anchors=[list(z) for z in anchors],transient_error_samples=shifts,peak4x=peak,route=route,quality='NOT_ASSESSED')
