"""B02 limited LPC inverse-filter/resynthesis; no natural identity qualification."""
import copy
import numpy as np
from scipy.signal import lfilter,correlate
from . import vocal_pitch_l1 as old
from .vocal_reference_envelope import compensate_envelope
SCOPE="R42_B02_L1_SYNTHETIC_ONLY"
LIMITS=old.LIMITS
CAPS={"vocal.formant.control":"CAP-R42-B02-FORMANT@1","vocal.timbre.restore":"CAP-R42-B02-TIMBRE@1"}
IMPL="IMPL-R42-B02-LPC@1"
def binding(x,cap,support,value,reference,protected,authority_ref,route):
    old.validate(x);old.need(cap in CAPS and type(authority_ref) is str and bool(authority_ref),"authority")
    old.need(type(support) is list and len(support)==2 and all(type(i) is int for i in support),"support")
    a,b=support;old.need(0<=a<b<=len(x) and 24000<=b-a<=144000,"support bounds")
    old.need(type(protected) is list and len(protected)<=32,"protected")
    last=0
    for w in protected:
        old.need(type(w) is list and len(w)==2 and all(type(i) is int for i in w) and last<=w[0]<w[1]<=len(x),"protected bounds");last=w[1]
    if cap.endswith("control"):
        old.need(type(value) in (int,float) and value in (-10,0,10) and reference is None and route=="LPC","explicit displacement")
    else:
        old.need(value is None and route in ("LPC","X41"),"reference route")
        old.validate(reference);old.need(reference.shape==x.shape,"aligned reference")
    return dict(scope=SCOPE,capability=cap,pcm_sha256=old.sha(x),reference_sha256=None if reference is None else old.sha(reference),sample_rate_hz=48000,frames=len(x),support=copy.deepcopy(support),value=value,protected=copy.deepcopy(protected),authority_ref=authority_ref,route=route,resources=copy.deepcopy(LIMITS))
def fit(x):
    x=x.astype(float);x=x[4800:-4800];scale=np.sqrt(np.mean(x*x))
    if scale<1e-7:return None
    x=x/scale
    a=np.column_stack([x[4-i:len(x)-i] for i in range(1,5)])
    c,_,rank,s=np.linalg.lstsq(a,-x[4:],rcond=None)
    if rank!=4 or s[-1]<=0 or s[0]/s[-1]>1e7:return None
    den=np.r_[1.,c];p=np.roots(den)
    if np.any(abs(p)>=1) or np.count_nonzero(p.imag>0)!=2:return None
    pairs=sorted((float(np.angle(z)*48000/(2*np.pi)),float(-48000*np.log(abs(z))/np.pi)) for z in p if z.imag>0)
    if not (450<=pairs[0][0]<=1100 and 1200<=pairs[1][0]<=2200 and all(40<=bw<=300 for _,bw in pairs)):return None
    r=lfilter(den,[1.],x)[4:];rms=np.sqrt(np.mean(r*r))
    if rms<1e-7:return None
    corr=correlate(r,r,method="fft")[len(r)-1:];periodicity=float(np.max(corr[240:601])/corr[0])
    if periodicity<.8:return None
    return den,pairs,periodicity,float(s[0]/s[-1])
def denominator(pairs):
    p=[]
    for f,bw in pairs:
        z=np.exp((-np.pi*bw+2j*np.pi*f)/48000);p.extend([z,z.conjugate()])
    return np.poly(p).real
def render(x,cap,support=None,value=None,*,reference=None,protected=None,authority_ref=None,authorize=None,route="LPC"):
    old.validate(x);old.need(cap in CAPS,"capability")
    r=dict(scope=SCOPE,capability=cap,input_sha256=old.sha(x),input_frames=len(x),route=route,professional_quality="NOT_ASSESSED",production_adoption=False,execution_authority=False)
    def out(y,state,**kw):return y,{**r,**kw,"state":state,"output_frames":len(y),"output_sha256":old.sha(y)}
    if support is None:return out(x.copy(),"NO_CHANGE")
    protected=[] if protected is None else protected
    q=binding(x,cap,support,value,reference,protected,authority_ref,route)
    try:ok=callable(authorize) and authorize(copy.deepcopy(q)) is True
    except Exception:ok=False
    old.need(ok,"exact fixture authority required")
    a,b=support
    if cap.endswith("control") and value==0:return out(x.copy(),"NO_CHANGE")
    if any(a<v and u<b for u,v in protected):return out(x.copy(),"ABSTAIN_PROTECTED")
    if route=="X41":
        try:y,rr=compensate_envelope(x,reference,a,b,explicit_dev=True)
        except ValueError:return out(x.copy(),"ABSTAIN_BASELINE")
        return out(y,"NO_CHANGE" if np.array_equal(x,y) else "RENDERED",baseline=rr,reference_sha256=old.sha(reference))
    model=fit(x[a:b])
    if model is None:return out(x.copy(),"ABSTAIN_SOURCE_MODEL")
    den,pairs,periodicity,condition=model
    common=dict(source_poles=pairs,source_denominator=den.tolist(),source_periodicity=periodicity,source_condition=condition)
    if cap.endswith("control"):
        target=[(pairs[0][0]*(1+value/100),pairs[0][1]),pairs[1]]
        if not 450<=target[0][0]<=1100:return out(x.copy(),"ABSTAIN_TARGET_BOUNDS",**common)
    else:
        ref=fit(reference[a:b]);common["reference_sha256"]=old.sha(reference)
        if ref is None:return out(x.copy(),"ABSTAIN_REFERENCE_MODEL",**common)
        _,target,rp,rc=ref;common.update(reference_periodicity=rp,reference_condition=rc)
        if all(abs(f/g-1)<=.01 and abs(bw/c-1)<=.1 for (f,bw),(g,c) in zip(pairs,target)):return out(x.copy(),"NO_CHANGE",target_poles=target,**common)
    dest=denominator(target)
    source=x[a:b].astype(float);exc=lfilter(den,[1.],source);synth=lfilter([1.],dest,exc)
    rms=lambda z:float(np.sqrt(np.mean(z[4800:-4800]**2)))
    if rms(synth)<1e-9:return out(x.copy(),"ABSTAIN_RESYNTHESIS",**common)
    gain=rms(source)/rms(synth);synth*=gain
    g=np.ones(b-a);edge=.5-.5*np.cos(np.pi*np.arange(960)/959);g[:960]=edge;g[-960:]=edge[::-1]
    y=x.copy();y[a:b]=((1-g)*source+g*synth).astype("<f4")
    common.update(target_poles=target,target_denominator=dest.tolist(),excitation_sha256=old.sha(exc),rms_gain=gain,attempted_pcm_sha256=old.sha(y))
    if not np.isfinite(y).all() or np.max(abs(y))>1:return out(x.copy(),"ABSTAIN_OUTPUT_GUARD",**common)
    old.need(np.array_equal(x[:a],y[:a]) and np.array_equal(x[b:],y[b:]) and x[a]==y[a] and x[b-1]==y[b-1],"support")
    return out(y,"RENDERED" if not np.array_equal(x,y) else "NO_CHANGE",**common)
def describe(index,cap):
    import acu_contract as a
    import technical_registry as reg
    old.need(cap in CAPS,"capability")
    closure=reg.query(index,CAPS[cap]);c=closure[CAPS[cap]];impl=closure[IMPL]
    old.need(c["title"]==cap and c["state"]=="LIMITED" and c["refs"]["implementations"]==[IMPL] and impl["scope"]==SCOPE and impl["state"]=="LIMITED","limited registry")
    local=cap.endswith("control")
    params={"displacement":dict(unit="percent",minimum=-10,maximum=10,default=0)} if local else {}
    d=dict(format=a.FORMAT,capability_id=cap,contract_version="0.1.0",implementation_id=IMPL,implementation_version="1.0.0",implementation_pin=a.digest(impl),registry_sha256=reg.sha(reg.canonical(index)),qualification_ref="B02:L1",qualification_state="LIMITED",problem="Explicit formant displacement or reference-conditioned source-filter restoration",when="Separately admitted stationary periodic two-pole-pair synthetic 48k mono source",not_when="Natural voice, arbitrary model orders, blind clean reference, arbitrary displacement, production",input_roles=["source","target"] if local else ["source","reference"],output_kind="audio",parameters=params,applicability_refs=["B02:L1","A04:B02"],license_ref="B02:private-project-reuse",requirements_ref="B02:numpy-2.5.5-scipy-1.17.0",evidence_refs=["B02:L1"],experience_refs=["X41","F07","B02:L1"],latency_policy="MEASURED",clock_policy="IDENTITY",budget_limits=copy.deepcopy(LIMITS),bypass_policy="NO_CHANGE")
    a.descriptor(d);return d

