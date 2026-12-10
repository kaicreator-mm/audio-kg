"""B03 L1 source-local timing DSP: composition of pinned WSOLA, not a live runner.

No paths, providers, models, or implicit timing inference. An explicit caller
authority callback is required for changed audio; the general ACU plan is not
that authority. This module does not qualify a route or publish a result.
"""
import copy
import hashlib
import numpy as np
from .vocal_local_timing import edit_local_timing

SCOPE="R42_B03_L1_SYNTHETIC_ONLY"
RATE=48000
LIMITS=dict(cpu_threads=2,gpu_bytes=0,memory_bytes=1073741824,disk_bytes=0,timeout_seconds=120)
CAPS={"vocal.timing.edit":"CAP-R42-B03-TIMING-EDIT@1",
      "vocal.timing.transient":"CAP-R42-B03-TIMING-TRANSIENT@1"}
IMPL="IMPL-R42-B03-MULTI-WSOLA@1"

def sha(pcm):
    return hashlib.sha256(pcm.tobytes()).hexdigest()

def _need(ok,msg):
    if not ok:raise ValueError(msg)

def validate_pcm(x):
    _need(type(x) is np.ndarray and x.dtype==np.dtype("<f4") and x.ndim==1
          and 4800<=len(x)<=1440000 and np.isfinite(x).all()
          and np.max(np.abs(x))<=1,"bounded normalized 48k mono f32")
    return x

def validate_windows(n,windows):
    _need(type(windows) is list and 1<=len(windows)<=4,"1-4 regions")
    last=0; source=[0]; target=[0]
    for w in windows:
        _need(type(w) is list and len(w)==4 and all(type(v) is int for v in w),"integer region")
        a,s,d,b=w
        _need(last<=a<s<b<=n and a<d<b and 24000<=b-a<=144000
              and d-s in (-1920,0,1920)
              and min(s-a,b-s,d-a,b-d)>=9600,"ordered bounded regions")
        for u,v in ((a,a),(s,d),(b,b)):
            if u==source[-1]:
                _need(v==target[-1],"clock boundary")
            else:
                _need(u>source[-1] and v>target[-1],"monotone clock")
                source.append(u);target.append(v)
        last=b
    if source[-1]!=n:source.append(n);target.append(n)
    return dict(source=source,target=target,nominal_only=True)

def identity(x,windows=None):
    return dict(route="NO_CHANGE",scope=SCOPE,input_sha256=sha(x),output_sha256=sha(x),
                input_frames=len(x),output_frames=len(x),clock_map=dict(source=[0,len(x)],target=[0,len(x)],nominal_only=True),
                windows=copy.deepcopy(windows or []),run_status="NOT_RUN",natural_timing="NOT_ASSESSED",
                listening="NOT_ASSESSED",production_adoption=False,publication=False)

def binding(x,windows,protect,authority_ref):
    validate_pcm(x);clock=validate_windows(len(x),windows)
    _need(type(protect) is bool and type(authority_ref) is str and bool(authority_ref),"explicit authority reference")
    return dict(scope=SCOPE,source_pcm_sha256=sha(x),frames=len(x),sample_rate_hz=RATE,
                windows=copy.deepcopy(windows),clock_map=clock,protect_transients=protect,
                authority_ref=authority_ref,resources=copy.deepcopy(LIMITS))

def render(x,windows=None,*,protect=False,authority_ref=None,authorize=None):
    """Render a bounded explicit edit with caller-owned source/recipe admission.

    Failed validation/authorization produces no output. The original ndarray is
    never mutated; results are in-memory only. No implicit resampling or clamp.
    """
    validate_pcm(x)
    if windows is None:return x.copy(),identity(x)
    q=binding(x,windows,protect,authority_ref)
    try: allowed=callable(authorize) and authorize(copy.deepcopy(q)) is True
    except Exception: allowed=False
    _need(allowed,"L1 execution authority unresolved")
    if all(s==d for a,s,d,b in windows):return x.copy(),identity(x,windows)
    y=x.copy()
    rows=[]
    for a,s,d,b in windows:
        if s==d:continue
        base,r=edit_local_timing(x,s,d,a,b,explicit_dev=True)
        y[a:b]=base[a:b]
        if protect:
            # Exact translated core (10ms), with a 10ms cosine shoulder on
            # either side. Declared anchor only, not automatic phoneme finding.
            radius=240;fade=480
            g=np.ones(2*(radius+fade)+1,dtype=float)
            edge=.5-.5*np.cos(np.pi*np.arange(fade)/(fade-1))
            g[:fade]=edge;g[-fade:]=edge[::-1]
            u=s-radius-fade;v=d-radius-fade;n=len(g)
            y[v:v+n]=((1-g)*y[v:v+n].astype(float)+g*x[u:u+n].astype(float)).astype("<f4")
            _need(np.array_equal(y[d-radius:d+radius+1],x[s-radius:s+radius+1]),"core retention")
        rows.append(dict(region=[a,s,d,b],baseline_receipt=r,protected_core_frames=481 if protect else 0))
    _need(len(y)==len(x) and np.isfinite(y).all() and np.max(np.abs(y))<=1,"unsafe output")
    last=0
    for a,s,d,b in windows:
        _need(np.array_equal(x[last:a],y[last:a]) and x[a]==y[a] and x[b-1]==y[b-1],"outside/edge support")
        if s==d:_need(np.array_equal(x[a:b],y[a:b]),"identity region")
        last=b
    _need(np.array_equal(x[last:],y[last:]),"outside support")
    return y,dict(route="L1_MULTI_WSOLA_PROTECTED" if protect else "L1_MULTI_WSOLA_COMPOSITION",
                  scope=SCOPE,input_sha256=q["source_pcm_sha256"],output_sha256=sha(y),
                  input_frames=len(x),output_frames=len(y),clock_map=q["clock_map"],windows=copy.deepcopy(windows),
                  regions=rows,run_status="RENDERED",natural_timing="NOT_ASSESSED",listening="NOT_ASSESSED",
                  production_adoption=False,publication=False)

def describe(index,capability):
    """Descriptor uses the existing exact registry, never implicit latest."""
    import acu_contract as acu
    import technical_registry as reg
    _need(capability in CAPS,"unknown capability")
    closure=reg.query(index,CAPS[capability])
    c=closure[CAPS[capability]];impl=closure[IMPL]
    _need(c["title"]==capability and c["state"]=="LIMITED" and
          c["refs"]["implementations"]==[IMPL] and impl["state"]=="LIMITED" and impl["scope"]==SCOPE,
          "explicit limited registry binding")
    d=dict(format=acu.FORMAT,capability_id=capability,contract_version="0.1.0",
           implementation_id=IMPL,implementation_version="1.0.0",implementation_pin=acu.digest(impl),
           registry_sha256=reg.sha(reg.canonical(index)),qualification_ref="B03:L1",
           qualification_state="LIMITED",problem="Bounded explicit multi-anchor timing and declared transient core protection",
           when="Exact separately admitted 48k mono synthetic source and explicit map",
           not_when="Natural note or phoneme inference, other geometry, real-source or production execution",
           input_roles=["source","target"],output_kind="audio",
           parameters={"anchor_count":dict(unit="count",minimum=1,maximum=4,default=1),
                       "protect_transients":dict(unit="flag",minimum=1,maximum=1,default=1)},
           applicability_refs=["B03:L1","A04:B03"],license_ref="B03:private-project-reuse",
           requirements_ref="B03:numpy-2.5.5",evidence_refs=["B03:L1"],experience_refs=["X47","X48","B03:L1"],
           latency_policy="MEASURED",clock_policy="EXPLICIT_MAP",budget_limits=copy.deepcopy(LIMITS),bypass_policy="NO_CHANGE")
    acu.descriptor(d)
    return d
