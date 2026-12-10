"""C01 bounded explicit 48k mono engineering DSP, no production runner.
Uses established peaking biquads, complementary FIR and one-pole dynamics.
No automatic phoneme inference, makeup gain, clipping or source acquisition.
"""
import copy,hashlib,math
import numpy as np
from scipy import signal as s
from scipy.ndimage import maximum_filter1d
from . import vocal_production_dsp as old
SCOPE="R42_C01_L1_SYNTHETIC_ONLY"
RATE=48000
LIMITS=dict(cpu_threads=2,gpu_bytes=0,memory_bytes=1073741824,disk_bytes=0,timeout_seconds=120)
ALIASES=["vocal.eq.parametric","vocal.eq.dynamic","vocal.dynamics.compress","vocal.dynamics.deess","audio.limit.truepeak","vocal.deplosive","vocal.breath.control"]
CAPS={k:"CAP-R42-C01-"+v+"@1" for k,v in zip(ALIASES,["PARAMETRIC","DYNAMIC-EQ","COMPRESS","DEESS","TRUEPEAK","DEPLOSIVE","BREATH"])}
IMPL="IMPL-R42-C01-PRODUCTION-L1@1"
def need(x,msg):
    if not x:raise ValueError(msg)
def sha(x):return hashlib.sha256(x.tobytes()).hexdigest()
def pcm(x):
    need(type(x) is np.ndarray,"explicit ndarray");return old._pcm(x)
def num(v,lo,hi):return type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi
def recipe(cap,p):
    need(cap in CAPS and type(p) is dict,"capability/recipe")
    if cap==ALIASES[0]:
        need(set(p)=={"bands"} and type(p["bands"]) is list and 1<=len(p["bands"])<=3,"bands")
        for b in p["bands"]:
            need(type(b) is list and len(b)==3 and num(b[0],100,10000) and num(b[1],.5,4) and num(b[2],-6,6),"band")
    elif cap in ALIASES[1:3]:
        keys={"threshold_db","attack_ms","release_ms"}|({"gain_db"} if cap==ALIASES[1] else {"ratio","knee_db","multiband"})
        need(set(p)==keys and num(p["threshold_db"],-36,-6) and num(p["attack_ms"],20,200) and num(p["release_ms"],50,400),"dynamics")
        if cap==ALIASES[1]:need(num(p["gain_db"],-9,0),"band gain")
        else:need(num(p["ratio"],1,6) and num(p["knee_db"],0,12) and type(p["multiband"]) is bool,"curve")
    elif cap==ALIASES[4]:
        need(set(p)=={"ceiling_dbtp"} and num(p["ceiling_dbtp"],-12,-1),"ceiling")
    else:
        need(set(p)=={"gain_db","event_frames"} and num(p["gain_db"],-9,0) and p["event_frames"]==9600 and type(p["event_frames"]) is int,"event recipe")
    return copy.deepcopy(p)
def binding(x,cap,p,authority_ref):
    pcm(x);p=recipe(cap,p)
    need(type(authority_ref) is str and bool(authority_ref),"explicit authority reference")
    return dict(scope=SCOPE,capability=cap,pcm_sha256=sha(x),clock=dict(sample_rate_hz=RATE,frame_count=len(x),source_channels=1),
                recipe=p,authority_ref=authority_ref,resources=copy.deepcopy(LIMITS))
def peaking(v,bands):
    y=v.astype(float)
    for f,q,g in bands:
        if g==0:continue
        A=10**(g/40);w=2*np.pi*f/RATE;alpha=np.sin(w)/(2*q)
        b=[1+alpha*A,-2*np.cos(w),1-alpha*A];a=[1+alpha/A,-2*np.cos(w),1-alpha/A]
        need(max(abs(np.roots(a)))<1,"unstable biquad")
        y=s.lfilter(b,a,y)
    return y
def split(v,cut,kind):
    h=s.firwin(257,cut,pass_zero=kind,fs=RATE)
    return s.fftconvolve(v,h,mode="same")
def envelope(v,p,mode):
    # Offline calibrated 10ms RMS frames; gain dB one-pole, no makeup.
    y=np.empty(len(v),float); prev=0.; targets=[]
    for k in range(0,len(v),480):
        seg=v[k:k+480];level=20*np.log10(max(float(np.sqrt(np.mean(seg*seg))),1e-10))
        over=level-p["threshold_db"]
        if mode=="dynamic":target=p["gain_db"] if over>0 else 0.
        else:
            knee=p["knee_db"];z=max(over,0.)
            if knee>0 and -knee/2<over<knee/2:z=(over+knee/2)**2/(2*knee)
            target=-(1-1/p["ratio"])*z
        tau=(p["attack_ms"] if target<prev else p["release_ms"])*RATE/1000
        g=target+(prev-target)*np.exp(-np.arange(1,len(seg)+1)/tau)
        y[k:k+len(seg)]=seg*10**(g/20);prev=float(g[-1]);targets.append(float(target))
    return y,targets
def meter(v,up=4):
    return float(np.max(np.abs(s.resample_poly(v.astype(float),up,1,window=("kaiser",8.0)))))
def truepeak(v,db):
    cap=10**(db/20);peak=meter(v)
    if peak<=cap:return v.copy(),dict(input_meter_peak=peak,output_meter_peak=peak,intervention_samples=0,lookahead_frames=240,release_frames=2400,correction=1.)
    # 4x sample envelope, future 5ms peak, immediate attack + smooth release.
    z=s.resample_poly(v.astype(float),4,1,window=("kaiser",8.0))
    pk=np.max(abs(z).reshape(-1,4),axis=1)
    future=maximum_filter1d(pk,size=481,mode="nearest",origin=-240)
    want=np.minimum(1.,(cap*10**(-.04/20))/np.maximum(future,1e-12))
    g=np.empty(len(v));last=1.;r=np.exp(-1/2400)
    for i,w in enumerate(want):
        last=min(w,1-(1-last)*r);g[i]=last
    y=v*g;out=meter(y);scale=min(1.,cap*10**(-.04/20)/max(out,1e-12))
    y*=scale
    return y,dict(input_meter_peak=peak,output_meter_peak=meter(y),intervention_samples=int(np.count_nonzero(g*scale<.999999)),
                  lookahead_frames=240,release_frames=2400,correction=float(scale))
def classify(z,cap):
    p=abs(np.fft.rfft(z.astype(float)))**2
    f=np.fft.rfftfreq(len(z),1/RATE);tot=max(float(p.sum()),1e-20)
    band=lambda a,b:float(p[(f>=a)&(f<b)].sum()/tot)
    rms=float(np.sqrt(np.mean(z*z)))
    if cap==ALIASES[3]:return rms>.035 and band(5000,9000)>.65
    if cap==ALIASES[5]:
        crest=float(np.max(abs(z)))/max(rms,1e-12)
        return rms>.015 and band(0,180)>.55 and crest>2.8
    q=p[(f>=2000)&(f<9000)]
    flat=float(np.exp(np.mean(np.log(np.maximum(q,1e-20))))/max(float(np.mean(q)),1e-20))
    return rms>.025 and band(2000,9000)>.75 and flat>.12
def events(v,cap,p):
    n=p["event_frames"];need(len(v)%n==0,"complete event grid")
    y=v.copy();selected=[];g=10**(p["gain_db"]/20)
    for i,k in enumerate(range(0,len(v),n)):
        z=v[k:k+n]
        if not classify(z,cap) or g==1:continue
        selected.append(i)
        if cap==ALIASES[3]:part=split(z,[5000,9000],False)
        elif cap==ALIASES[5]:part=split(z,180,True)
        else:part=z
        w=np.ones(n);edge=.5-.5*np.cos(np.pi*np.arange(240)/239)
        w[:240]=edge;w[-240:]=edge[::-1]
        y[k:k+n]=z-(1-g)*w*part
    return y,dict(selected_events=selected,event_frames=n)
def render(x,cap=None,p=None,*,authority_ref=None,authorize=None):
    pcm(x)
    if cap is None and p is None:
        return x.copy(),dict(route="NO_CHANGE",run_status="NOT_RUN",scope=SCOPE,input_sha256=sha(x),output_sha256=sha(x),frames=len(x),latency="OFFLINE_NO_EDIT",professional_quality="NOT_ASSESSED",production_adoption=False)
    q=binding(x,cap,p,authority_ref)
    try:allowed=callable(authorize) and authorize(copy.deepcopy(q)) is True
    except Exception:allowed=False
    need(allowed,"scope or authority unresolved")
    v=x.astype(float);detail={}
    if cap==ALIASES[0]:y=peaking(v,p["bands"])
    elif cap==ALIASES[1]:
        band=split(v,[5000,9000],False);edited,tar=envelope(band,p,"dynamic");y=v+(edited-band);detail=dict(target_gain_db=tar)
    elif cap==ALIASES[2]:
        if p["multiband"]:
            low=split(v,2000,True);hi=v-low
            a,ta=envelope(low,p,"compress");b,tb=envelope(hi,p,"compress");y=a+b;detail=dict(low_target=ta,high_target=tb)
        else:y,tar=envelope(v,p,"compress");detail=dict(target_gain_db=tar)
    elif cap==ALIASES[4]:y,detail=truepeak(v,p["ceiling_dbtp"])
    else:y,detail=events(v,cap,p)
    need(len(y)==len(x),"geometry");y=old._out(y)
    same=np.array_equal(x,y)
    return y,dict(route="NO_CHANGE" if same else "L1_"+CAPS[cap].split("@")[0],scope=SCOPE,capability=cap,
                  recipe=copy.deepcopy(p),input_sha256=sha(x),output_sha256=sha(y),frames=len(y),run_status="NOT_RUN" if same else "RENDERED",
                  latency=dict(mode="OFFLINE_NONSTREAMING_LENGTH_PRESERVED",lookahead_frames=240 if cap==ALIASES[4] else 0,
                               frame_control=480 if cap in ALIASES[1:3] else None),detail=detail,
                  professional_quality="NOT_ASSESSED",production_adoption=False)
def describe(index,cap):
    import acu_contract as a
    import technical_registry as r
    need(cap in CAPS,"capability")
    c=r.query(index,CAPS[cap]);im=c[IMPL]
    need(c[CAPS[cap]]["title"]==cap and c[CAPS[cap]]["state"]=="LIMITED" and im["state"]=="LIMITED" and im["scope"]==SCOPE,"registry scope")
    # Complete recipe is bound by typed target digest, not flattened to fake scalar fields.
    d=dict(format=a.FORMAT,capability_id=cap,contract_version="0.1.0",implementation_id=IMPL,implementation_version="1.0.0",
           implementation_pin=a.digest(im),registry_sha256=r.sha(r.canonical(index)),qualification_ref="C01:L1",qualification_state="LIMITED",
           problem="Explicit bounded vocal production "+cap,when="Separately admitted synthetic mono48k source and exact recipe control",
           not_when="Natural phoneme inference, unsupported geometry, real-source or production use",
           input_roles=["source","target"],output_kind="audio",parameters={"recipe_revision":dict(unit="count",minimum=1,maximum=1,default=1)},
           applicability_refs=["C01:L1","A04:C01"],license_ref="C01:private-project-reuse",requirements_ref="C01:numpy-scipy-pinned",
           evidence_refs=["C01:L1"],experience_refs=["X43","C01:L1"],latency_policy="MEASURED",clock_policy="IDENTITY",budget_limits=copy.deepcopy(LIMITS),bypass_policy="NO_CHANGE")
    a.descriptor(d);return d
