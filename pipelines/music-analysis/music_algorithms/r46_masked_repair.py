"""Explicit short-mask conventional repair, generated engineering scope."""
import hashlib,json
import numpy as np
from scipy.signal import resample_poly
from .r44_candidates.p05_repair.repair import declick_ar

def sha(b):return hashlib.sha256(b).hexdigest()
def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def clock(x,rate):return sha(canon(dict(scope='GENERATED_MONO_ZERO_ORIGIN',pcm_sha256=sha(x.tobytes()),rate=rate,frames=len(x),channels=1,format='f32le')))
def rms(x):return float(np.sqrt(np.mean(np.asarray(x,dtype=float)**2)))
def hold(reason,**kw):return dict(state='ABSTAIN',reason=reason,execution_authority=False,**kw)
def render_generated(x,c,pin,*,authorize=None,generated_dev=False):
    def no(reason,**kw):return x.copy(),hold(reason,**kw)
    if generated_dev is not True:return no('GENERATED_SCOPE')
    try:
        if sha(canon(c))!=pin:return no('CONTEXT_PIN')
        if set(c)!=set(('rate','clock_id','source_sha256','mask','protected','defect_evidence','role')):return no('CONTEXT_FIELDS')
        if c['role']!='GENERATED_EXPLICIT_MASK' or c['defect_evidence']!='KNOWN_INSERTED_SHORT_CLICK':return no('UNKNOWN_DEFECT')
        if type(c['rate']) is not int or c['rate']!=48000:return no('SAMPLE_RATE')
        if not isinstance(x,np.ndarray) or x.dtype!=np.dtype('<f4') or x.ndim!=1 or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(abs(x))>1:return no('GEOMETRY')
        if c['source_sha256']!=sha(x.tobytes()) or c['clock_id']!=clock(x,48000):return no('SOURCE_CLOCK')
        def span(v):return isinstance(v,list) and len(v)==2 and all(type(k) is int for k in v) and 0<=v[0]<v[1]<=len(x)
        if not span(c['mask']):return no('MASK')
        a,b=c['mask'];n=b-a
        if not 1<=n<=64 or a<1600 or b+1600+n>len(x):return no('MASK_SUPPORT')
        if not isinstance(c['protected'],list) or not all(span(v) for v in c['protected']):return no('PROTECTION')
        if any(max(a,l)<min(b,r) for l,r in c['protected']):return no('PROTECTED_MASK')
        # Blind neighborhood witnesses: withhold two same-length intact
        # spans, compare the existing AR predictor to linear interpolation.
        witnesses=[]
        for l in (a-1024-n,b+1024):
            r=l+n
            z=declick_ar(x.copy(),[(l,r)])
            if z.status!='RENDERED':return no('CONTEXT_UNPREDICTABLE')
            actual=x[l:r].astype(float)
            baseline=np.linspace(float(x[l-1]),float(x[r]),n+2)[1:-1]
            e=rms(z.audio[l:r]-actual);e0=rms(baseline-actual);level=rms(x[l-512:r+512])
            if level<.005 or e0<1e-7 or e>.5*e0 or e>.04*level:return no('WITNESS_MISMATCH',ar_rmse=e,linear_rmse=e0)
            witnesses.append(dict(start=l,ar_rmse=e,linear_rmse=e0,context_rms=level))
        proposal=dict(state='PROPOSAL',context_sha256=pin,mask=[a,b],witnesses=witnesses,route='P05_DECLICK_AR',execution_authority=False)
        try:ok=callable(authorize) and authorize(pin,json.loads(canon(c)),json.loads(canon(proposal))) is True
        except Exception:ok=False
        if not ok:return no('AUTHORITY')
        z=declick_ar(x.copy(),[(a,b)])
        if z.status!='RENDERED':return no('BACKEND_REFUSED',backend=z.reason)
        y=z.audio
        if y.shape!=x.shape or y.dtype!=x.dtype or not np.isfinite(y).all() or y[:a].tobytes()!=x[:a].tobytes() or y[b:].tobytes()!=x[b:].tobytes():return no('MASK_ESCAPE')
        change=rms(y[a:b].astype(float)-x[a:b].astype(float))
        floor=max(.03,5*max(v['ar_rmse'] for v in witnesses))
        if change<floor:return no('NO_LOCAL_DEFECT_WITNESS',change_rms=change)
        before=float(np.max(np.abs(np.diff(x[a-1:b+1].astype(float)))))
        after=float(np.max(np.abs(np.diff(y[a-1:b+1].astype(float)))))
        if before<.08 or after>.5*before:return no('JUMP_NOT_REDUCED',before=before,after=after)
        peak=float(np.max(np.abs(resample_poly(y.astype(float),4,1,window=('kaiser',8)))))
        if peak>1:return no('PEAK_PROXY',peak4x=peak)
        return y,dict(proposal,state='RENDERED_GENERATED',output_sha256=sha(y.tobytes()),change_rms=change,jump_before=before,jump_after=after,peak4x=peak,quality='NOT_ASSESSED')
    except Exception as exc:return no('ROUTE_REFUSED',exception_type=type(exc).__name__)
