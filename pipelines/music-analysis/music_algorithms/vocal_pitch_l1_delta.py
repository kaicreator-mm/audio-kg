"""Focused B01 L1 successor: pinned global CLI and monocomponent phase modulation."""
import copy,hashlib,pathlib,subprocess
import numpy as np
from scipy.signal import hilbert
from . import vocal_pitch_l1 as old
from .vocal_note_center_correction import plan_center
SCOPE="R42_B01_P1_DELTA_L1_SYNTHETIC_ONLY"
LIMITS=old.LIMITS
PINS={
"/usr/bin/ffmpeg":"ed16af623947494a72e284b6eb8ff225f2da22b38b5d5069c2fd4b4ba3384e41",
"/lib/x86_64-linux-gnu/libavfilter.so.9":"863ec5f6b0d32cbc64a10048e987a2bba79e3852abc73dfcb9a435158fc75f24",
"/lib/x86_64-linux-gnu/libswresample.so.4":"d6ca325614995109ee64b2b2e7dc2d2e5a6a67daba26fed101f0a44b65abc1b1",
"/lib/x86_64-linux-gnu/libavutil.so.58":"11b0836441b899e1b2183fc10eda5a5f637c03547fdfe5b97774e2cbd5aeb72c",
"/lib/x86_64-linux-gnu/librubberband.so.2":"97c10ec8328a9d5dab1b2e4c562f0a43402a30dacf9bdb20287691331e751670",
"/lib/x86_64-linux-gnu/libavcodec.so.60":"8231c9aecba7d02c132de0e16195ccb3e8002a235a5f364b3635df09e7f513e0",
"/lib/x86_64-linux-gnu/libavformat.so.60":"5f0970c52b7723037a7f6357cc1931879513449f742240fff7c37ceb7175ac9f",
"/usr/share/doc/ffmpeg/copyright":"2be0250f940dc7137c2fb48abdfa3aa09c5900c7e3614127306f0774309d182f",
"/usr/share/doc/librubberband2/copyright":"80f712399b0d8c1ce4522816f88e7192b5e403cd88a035a6583bfff9b382ff19"}
CAPS={"vocal.pitch.shift":"CAP-R42-B01-GLOBAL-SHIFT@1","vocal.pitch.expression":"CAP-R42-B01-PHASE-EXPRESSION@1"}
IMPLS={"vocal.pitch.shift":"IMPL-R42-B01-GLOBAL-CLI@1","vocal.pitch.expression":"IMPL-R42-B01-PHASE-EXPRESSION@1"}
def binding(x,cap,support,value,protected,authority_ref,route):
    old.validate(x)
    old.need(cap in CAPS and type(authority_ref) is str and bool(authority_ref),"authority")
    if cap.endswith("shift"):
        old.need(support==[0,len(x)] and protected==[] and type(value) in (int,float) and value in (-50,0,50) and route in ("RESAMPLE_ATEMPO","RUBBERBAND"),"global scope")
    else:
        old.need(route=="PHASE","phase route")
        old.binding(x,cap,support,value,protected,authority_ref)
    return dict(scope=SCOPE,capability=cap,pcm_sha256=old.sha(x),sample_rate_hz=48000,frames=len(x),support=copy.deepcopy(support),value=value,protected=copy.deepcopy(protected),route=route,authority_ref=authority_ref,resources=copy.deepcopy(LIMITS))
def verify_runtime():
    for p,h in PINS.items():
        old.need(hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()==h,"runtime pin mismatch: "+p)
    return dict(PINS)
def render(x,cap,support=None,value=None,*,protected=None,authority_ref=None,authorize=None,route=None):
    old.validate(x);old.need(cap in CAPS,"capability")
    r=dict(scope=SCOPE,capability=cap,input_sha256=old.sha(x),input_frames=len(x),route=route,production_adoption=False,execution_authority=False)
    def out(y,state,**kw):
        return y,{**r,**kw,"state":state,"output_frames":len(y),"output_sha256":old.sha(y)}
    if support is None:return out(x.copy(),"NO_CHANGE")
    protected=[] if protected is None else protected
    q=binding(x,cap,support,value,protected,authority_ref,route)
    try:ok=callable(authorize) and authorize(copy.deepcopy(q)) is True
    except Exception:ok=False
    old.need(ok,"exact L1 fixture authority required")
    if cap.endswith("shift"):
        if value==0:return out(x.copy(),"NO_CHANGE")
        pins=verify_runtime();ratio=2**(value/1200)
        if route=="RESAMPLE_ATEMPO":
            native=round(48000*ratio);filt=f"asetrate={native},aresample=48000,atempo={48000/native:.16g}"
        else:filt=f"rubberband=tempo=1:pitch={ratio:.16g}:formant=shifted:pitchq=quality"
        cmd=["/usr/bin/ffmpeg","-hide_banner","-loglevel","error","-nostdin","-threads","1","-filter_threads","1","-f","f32le","-ar","48000","-ac","1","-i","pipe:0","-af",filt,"-c:a","pcm_f32le","-f","f32le","pipe:1"]
        z=subprocess.run(cmd,input=x.tobytes(),capture_output=True,check=True,timeout=45)
        old.need(not z.stderr and len(z.stdout)%4==0 and len(z.stdout)>0,"CLI output")
        raw=np.frombuffer(z.stdout,dtype="<f4").copy();delta=len(raw)-len(x)
        common=dict(runtime_pins=pins,filter=filt,raw_frames=len(raw),raw_delta_frames=delta,raw_sha256=old.sha(raw),formants="NOT_ASSESSED")
        if abs(delta)>960 or not np.isfinite(raw).all() or np.max(abs(raw))>1:return out(x.copy(),"ABSTAIN_GLOBAL_GEOMETRY",**common)
        if delta<0:
            raw[-240:]*=np.linspace(1,0,240,dtype=np.float32);y=np.pad(raw,(0,-delta));adjust="TAPER_AND_PAD"
        else:y=raw[:len(x)].copy();adjust="TRUNCATE" if delta else "EXACT"
        return out(y,"RENDERED",duration_adjustment=adjust,**common)
    a,b=support
    if value is None:return out(x.copy(),"ABSTAIN_TARGET_REQUIRED")
    obs=old.observe(x,a,b)
    if obs is None:return out(x.copy(),"ABSTAIN_UNVOICED")
    plan=plan_center(obs[:,1],value)
    if plan["state"]!="EXPLICIT_CENTER_CORRECTION_DEV":return out(x.copy(),plan["state"],plan=plan)
    start,stop=a+4800,b-4800
    if any(start<v and u<stop for u,v in protected):return out(x.copy(),"ABSTAIN_PROTECTED",plan=plan)
    z=hilbert(x[a:b].astype(float));amp=abs(z);phase=np.unwrap(np.angle(z))
    interior=amp[4800:-4800];mid=float(np.median(interior));p05,p95=np.percentile(interior,[5,95]);f0=float(np.median(obs[:,1]))
    power=abs(np.fft.rfft(x[a:b].astype(float)*np.hanning(b-a)))**2
    f=np.fft.rfftfreq(b-a,1/48000);outside=float(power[(f<.75*f0)|(f>1.25*f0)].sum()/max(power.sum(),1e-30))
    desc=dict(envelope_median=mid,envelope_p05=float(p05),envelope_p95=float(p95),f0_median=f0,outside_band_energy_ratio=outside)
    if mid<.03 or p05<.5*mid or p95>1.5*mid or outside>.01 or np.any(np.diff(phase[4800:-4800])<=0):
        return out(x.copy(),"ABSTAIN_NONMONOCOMPONENT",plan=plan,descriptors=desc)
    ratio=2**(plan["cents"]/1200);anchor=phase[(b-a)//2]
    wave=amp*np.cos(anchor+(phase-anchor)*ratio)
    y=x.copy();g=np.ones(stop-start);edge=.5-.5*np.cos(np.pi*np.arange(960)/959);g[:960]=edge;g[-960:]=edge[::-1]
    y[start:stop]=((1-g)*x[start:stop]+g*wave[4800:-4800]).astype("<f4")
    c=old.contour(x,y,a,b)
    common=dict(plan=plan,descriptors=desc,support=[start,stop],attempted_pcm_sha256=old.sha(y),contour_change_rmse_cents=c)
    if c is None or c>.5 or not np.isfinite(y).all() or np.max(abs(y))>1:return out(x.copy(),"ABSTAIN_CONTOUR",**common)
    old.need(np.array_equal(x[:start],y[:start]) and np.array_equal(x[stop:],y[stop:]) and x[start]==y[start] and x[stop-1]==y[stop-1],"support")
    return out(y,"RENDERED",**common)
def describe(index,cap):
    import acu_contract as a
    import technical_registry as reg
    old.need(cap in CAPS,"capability")
    closure=reg.query(index,CAPS[cap]);c=closure[CAPS[cap]];impl=closure[IMPLS[cap]]
    old.need(c["title"]==cap and c["state"]=="LIMITED" and c["refs"]["implementations"]==[IMPLS[cap]] and impl["state"]=="LIMITED" and impl["scope"]==SCOPE,"limited registry")
    params={"cents":dict(unit="cents",minimum=-50,maximum=50,default=0)} if cap.endswith("shift") else {"target_hz":dict(unit="Hz",minimum=50,maximum=600,default=205)}
    d=dict(format=a.FORMAT,capability_id=cap,contract_version="0.1.0",implementation_id=IMPLS[cap],implementation_version="1.0.0",implementation_pin=a.digest(impl),registry_sha256=reg.sha(reg.canonical(index)),qualification_ref="B01:P1:L1",qualification_state="LIMITED",problem="Pinned global pitch or bounded monocomponent contour-preserving pitch correction",when="Separately admitted mono48k synthetic control",not_when="Natural multi-harmonic voice, arbitrary shifts, other runtime or production",input_roles=["source","target"],output_kind="audio",parameters=params,applicability_refs=["B01:P1:L1","A04:B01"],license_ref="B01:private-project-reuse",requirements_ref="B01:P1:exact-runtime",evidence_refs=["B01:P1:L1"],experience_refs=["B01:L1","B01:P1:L1","X40","X41"],latency_policy="MEASURED",clock_policy="IDENTITY",budget_limits=copy.deepcopy(LIMITS),bypass_policy="NO_CHANGE")
    a.descriptor(d);return d

