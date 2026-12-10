"""B01 bounded local pitch ACUs; mature TD-PSOLA reuse, no natural target inference."""
import copy,hashlib
import numpy as np
from scipy.signal import hilbert
from .vocal_local_pitch_edit import edit_local_pitch
from .vocal_note_center_correction import plan_center,track_epochs,correct_center
from .vocal_phase_epoch_tracking import track_correlated_epochs
SCOPE="R42_B01_L1_SYNTHETIC_ONLY"
LIMITS=dict(cpu_threads=2,gpu_bytes=0,memory_bytes=1073741824,disk_bytes=0,timeout_seconds=120)
CAPS={k:"CAP-R42-B01-"+k.split(".")[-1].upper()+"@1" for k in ("vocal.pitch.shift","vocal.pitch.correct","vocal.pitch.expression")}
IMPL="IMPL-R42-B01-LOCAL-PSOLA@1"
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(x):return hashlib.sha256(x.tobytes()).hexdigest()
def validate(x):
    need(type(x) is np.ndarray and x.dtype==np.dtype("<f4") and x.ndim==1 and 4800<=len(x)<=1440000 and np.isfinite(x).all() and np.max(abs(x))<=1,"geometry")
def binding(x,cap,support,value,protected,authority_ref,guard=True):
    validate(x);need(cap in CAPS,"capability");need(type(guard) is bool,"explicit guard route")
    need(type(support) is list and len(support)==2 and all(type(i) is int for i in support),"integer support")
    a,b=support;need(0<=a<b<=len(x) and 24000<=b-a<=144000,"support bounds")
    need(type(protected) is list and len(protected)<=32,"protected intervals")
    last=0
    for w in protected:
        need(type(w) is list and len(w)==2 and all(type(i) is int for i in w) and last<=w[0]<w[1]<=len(x),"protected bounds");last=w[1]
    if cap=="vocal.pitch.shift":need(type(value) in (int,float) and value in (-50,0,50),"bounded cents")
    else:need(value is None or (type(value) in (int,float) and np.isfinite(value) and 50<=value<=600),"explicit Hz or absent")
    need(type(authority_ref) is str and bool(authority_ref),"authority reference")
    return dict(scope=SCOPE,capability=cap,pcm_sha256=sha(x),sample_rate_hz=48000,frames=len(x),support=copy.deepcopy(support),value=value,protected=copy.deepcopy(protected),guard=guard,authority_ref=authority_ref,resources=copy.deepcopy(LIMITS))
def observe(x,a,b):
    z=hilbert(x[a:b].astype(float));phase=np.unwrap(np.angle(z))/(2*np.pi)
    k=np.arange(4800,b-a-4800+1,480)
    if k[-1]!=b-a-4800:k=np.r_[k,b-a-4800]
    f=(phase[k+480]-phase[k-480])*50
    if len(f)<12 or np.min(abs(z[k]))<.03 or not np.isfinite(f).all() or np.any((f<80)|(f>600)):return None
    c=1200*np.log2(f)
    if np.ptp(c)>160:return None
    return np.column_stack([k+a,f])
def contour(x,y,a,b):
    # Same fixed estimator, on settled interior; not independent natural truth.
    k=np.arange(a+9600,b-9600,480)
    if len(k)<12:return None
    def f(z):
        ph=np.unwrap(np.angle(hilbert(z[a:b].astype(float))))/(2*np.pi)
        u=k-a
        return (ph[u+480]-ph[u-480])*50
    f0,g=f(x),f(y)
    if not np.isfinite(g).all() or np.any(f0<=0) or np.any(g<=0):return None
    c=1200*np.log2(g/f0);return float(np.sqrt(np.mean((c-np.median(c))**2)))
def render(x,cap,support=None,value=None,*,protected=None,authority_ref=None,authorize=None,guard=True):
    validate(x);need(cap in CAPS,"capability")
    r=dict(scope=SCOPE,capability=cap,input_sha256=sha(x),input_frames=len(x),professional_quality="NOT_ASSESSED",production_adoption=False,execution_authority=False)
    def out(y,state,**kw):
        return y,{**r,**kw,"state":state,"output_frames":len(y),"output_sha256":sha(y)}
    if support is None:return out(x.copy(),"NO_CHANGE")
    protected=[] if protected is None else protected
    q=binding(x,cap,support,value,protected,authority_ref,guard)
    try:ok=callable(authorize) and authorize(copy.deepcopy(q)) is True
    except Exception:ok=False
    need(ok,"exact L1 fixture authority required")
    a,b=support
    if cap=="vocal.pitch.shift" and value==0:return out(x.copy(),"NO_CHANGE")
    if cap!="vocal.pitch.shift" and value is None:return out(x.copy(),"ABSTAIN_TARGET_REQUIRED")
    obs=observe(x,a,b)
    if obs is None:return out(x.copy(),"ABSTAIN_UNVOICED")
    marks=(track_correlated_epochs if guard and cap=="vocal.pitch.expression" else track_epochs)(x,obs,a+4800,b-4800)
    if marks is None:return out(x.copy(),"ABSTAIN_EPOCHS")
    if cap=="vocal.pitch.shift":
        y,rr=edit_local_pitch(x,marks,value,explicit_dev=True);plan={"state":"EXPLICIT_SHIFT","cents":value}
    else:
        y,rr=correct_center(x,marks,obs[:,1],value,explicit_dev=True);plan=rr["plan"];rr=rr["render"]
    if rr["route"]=="NO_CHANGE":return out(x.copy(),plan["state"],plan=plan,baseline=rr)
    start,stop=rr["start"],rr["stop"]
    need(a<=start<stop<=b and len(y)==len(x) and np.array_equal(x[:start],y[:start]) and np.array_equal(x[stop:],y[stop:]) and x[start]==y[start] and x[stop-1]==y[stop-1],"support")
    g=contour(x,y,a,b)
    common=dict(plan=plan,baseline=rr,attempted_pcm_sha256=sha(y),contour_change_rmse_cents=g,support=[start,stop],guard=guard)
    if guard and any(start<v and u<stop for u,v in protected):return out(x.copy(),"ABSTAIN_PROTECTED",**common)
    if guard and cap=="vocal.pitch.expression" and (g is None or g>.5):return out(x.copy(),"ABSTAIN_CONTOUR",**common)
    return out(y,"RENDERED",**common)
def describe(index,capability):
    import acu_contract as a
    import technical_registry as reg
    need(capability in CAPS,"capability")
    closure=reg.query(index,CAPS[capability]);c=closure[CAPS[capability]];impl=closure[IMPL]
    need(c["title"]==capability and c["state"]=="LIMITED" and c["refs"]["implementations"]==[IMPL] and impl["state"]=="LIMITED" and impl["scope"]==SCOPE,"explicit limited registry")
    params={"cents":dict(unit="cents",minimum=-50,maximum=50,default=0)} if capability.endswith("shift") else {"target_hz":dict(unit="Hz",minimum=50,maximum=600,default=220)}
    d=dict(format=a.FORMAT,capability_id=capability,contract_version="0.1.0",implementation_id=IMPL,implementation_version="1.0.0",implementation_pin=a.digest(impl),registry_sha256=reg.sha(reg.canonical(index)),qualification_ref="B01:L1",qualification_state="LIMITED",problem="Explicit bounded pitch shift, center correction and expression guard",when="Separately admitted mono48k synthetic voiced support and explicit control",not_when="Natural target inference, unsupported shift/geometry, real-source or production",input_roles=["source","target"],output_kind="audio",parameters=params,applicability_refs=["B01:L1","A04:B01"],license_ref="B01:private-project-reuse",requirements_ref="B01:numpy-2.5.5-scipy-1.17.0",evidence_refs=["B01:L1"],experience_refs=["X40","X41","F06","B01:L1"],latency_policy="MEASURED",clock_policy="IDENTITY",budget_limits=copy.deepcopy(LIMITS),bypass_policy="NO_CHANGE")
    a.descriptor(d);return d

