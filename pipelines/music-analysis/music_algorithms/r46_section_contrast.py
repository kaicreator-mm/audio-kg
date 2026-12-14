"""Generated-only bounded section contrast; no hook or chorus truth inference."""
import hashlib,json
import numpy as np
from scipy.signal import resample_poly

def sha(b):return hashlib.sha256(b).hexdigest()
def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def clock(x,rate):return sha(canon(dict(scope='GENERATED_STEREO_ZERO_ORIGIN',pcm_sha256=sha(x.tobytes()),rate=rate,frames=len(x),channels=2,format='f32le')))
def rms_db(x):
    e=float(np.mean(x.astype(float)**2))
    return None if e<1e-10 else 10*np.log10(e)
def peak4(x):return float(np.max(np.abs(resample_poly(x.astype(float),4,1,axis=0,window=('kaiser',8)))))
def hold(reason,**kw):return dict(state='ABSTAIN',reason=reason,execution_authority=False,**kw)
def validate(x,c,pin):
    if sha(canon(c))!=pin:return 'CONTEXT_PIN'
    if set(c)!=set(('rate','clock_id','source_sha256','baseline','target','contrast_delta_db','protected','role','section_evidence')):return 'CONTEXT_FIELDS'
    if c['role']!='GENERATED_EXPLICIT_SECTIONS' or c['section_evidence']!='CALLER_EXPLICIT':return 'UNKNOWN_SECTION_ROLE'
    if type(c['rate']) is not int or c['rate']!=48000:return 'SAMPLE_RATE'
    if not isinstance(x,np.ndarray) or x.dtype!=np.dtype('<f4') or x.ndim!=2 or x.shape[1]!=2 or not 96000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:return 'GEOMETRY'
    if c['source_sha256']!=sha(x.tobytes()) or c['clock_id']!=clock(x,c['rate']):return 'SOURCE_CLOCK'
    def span(z):return isinstance(z,list) and len(z)==2 and all(type(i) is int for i in z) and 0<=z[0]<z[1]<=len(x)
    if not span(c['baseline']) or not span(c['target']):return 'SUPPORT'
    a,b=c['baseline'];i,j=c['target']
    if min(b-a,j-i)<24000 or max(a,i)<min(b,j):return 'SUPPORT'
    p=c['protected']
    if not isinstance(p,list) or not all(span(z) for z in p):return 'PROTECTION'
    if any(max(i,l)<min(j,r) for l,r in p):return 'PROTECTED_TARGET'
    d=c['contrast_delta_db']
    if type(d) not in (int,float) or not np.isfinite(d) or abs(d)>1.5:return 'GAIN_BOUND'
    return None
def propose(x,c,pin):
    try:
        err=validate(x,c,pin)
        if err:return hold(err)
        a,b=c['baseline'];i,j=c['target'];fade=4800
        base=rms_db(x[a:b]);target=rms_db(x[i+fade:j-fade])
        if base is None or target is None:return hold('LOW_ENERGY')
        d=c['contrast_delta_db']
        if d==0:return dict(state='NO_CHANGE',execution_authority=False)
        # Positive linked gain has no privilege over headroom; never auto-limit.
        g=10**(d/20)
        if d>0 and float(np.max(np.abs(x[i:j])))*g>10**(-1/20):return hold('HEADROOM')
        return dict(state='PROPOSAL',context_sha256=pin,baseline_dbfs=float(base),target_core_dbfs=float(target),contrast_before_db=float(target-base),target_contrast_db=float(target-base+d),gain_db=float(d),fade_frames=fade,execution_authority=False,section_truth='NOT_INFERRED')
    except (TypeError,ValueError,KeyError,IndexError):return hold('INVALID_CONTEXT')
def render_generated(x,c,pin,*,authorize=None,generated_dev=False):
    if generated_dev is not True:return x.copy(),hold('GENERATED_SCOPE')
    p=propose(x,c,pin)
    if p['state']!='PROPOSAL':return x.copy(),p
    try:ok=callable(authorize) and authorize(pin,json.loads(canon(c)),dict(p)) is True
    except Exception:ok=False
    if not ok:return x.copy(),hold('AUTHORITY')
    i,j=c['target'];a,b=c['baseline'];fade=p['fade_frames'];g=10**(p['gain_db']/20)
    w=.5-.5*np.cos(np.linspace(0,np.pi,fade))
    env=np.ones(j-i);env[fade:-fade]=g;env[:fade]=1+(g-1)*w;env[-fade:]=1+(g-1)*w[::-1]
    y=x.copy();y[i:j]=(x[i:j].astype(float)*env[:,None]).astype('<f4')
    if not np.isfinite(y).all() or y.shape!=x.shape or y[:i].tobytes()!=x[:i].tobytes() or y[j:].tobytes()!=x[j:].tobytes() or y[i].tobytes()!=x[i].tobytes() or y[j-1].tobytes()!=x[j-1].tobytes():return x.copy(),hold('GEOMETRY_OR_SEAM')
    pk=peak4(y);before=peak4(x)
    if pk>10**(-1/20):return x.copy(),hold('PEAK_PROXY',peak4x=pk,input_peak4x=before)
    core=rms_db(y[i+fade:j-fade]);ref=rms_db(y[a:b])
    if core is None or ref is None:return x.copy(),hold('LOW_ENERGY_AFTER_RENDER')
    err=abs(core-ref-p['target_contrast_db'])
    residual=float(np.max(np.abs(y[i:j].astype(float)/env[:,None]-x[i:j].astype(float))))
    if err>1e-5 or residual>2e-7 or not np.array_equal(np.signbit(y),np.signbit(x)):return x.copy(),hold('MATCHED_CONTROL')
    return y,dict(p,state='RENDERED_GENERATED',output_sha256=sha(y.tobytes()),contrast_after_db=float(core-ref),contrast_error_db=float(err),inverse_gain_residual=residual,peak4x=pk,input_peak4x=before,quality='NOT_ASSESSED')
