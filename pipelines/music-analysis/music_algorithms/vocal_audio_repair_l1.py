"""C02 explicit bounded source-local L1 repair. No real-source authority or auto repair.
Reuse existing profile Wiener and short Hermite primitives; diagnosis and repair distinct.
"""
import copy,hashlib
import numpy as np
from scipy.ndimage import median_filter
from . import vocal_audio_repair as old
from .vocal_production_dsp import _pcm
SCOPE="R42_C02_L1_SYNTHETIC_ONLY"
LIMITS=dict(cpu_threads=2,gpu_bytes=0,memory_bytes=1073741824,disk_bytes=0,timeout_seconds=120)
ALIASES=["audio.defect.detect","audio.denoise","audio.declip","audio.declick","audio.spectral.repair"]
CAPS={k:"CAP-R42-C02-"+v+"@1" for k,v in zip(ALIASES,["DETECT","DENOISE","DECLIP","DECLICK","SPECTRAL"])}
IMPL="IMPL-R42-C02-REPAIR-L1@1"
KINDS=["STATIONARY_NOISE","NONSTATIONARY_NOISE","CLIPPING","CLICK","SPECTRAL_DROPOUT"]
NFFT=960
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(x):return hashlib.sha256(x.tobytes()).hexdigest()
def pcm(x):
    need(type(x) is np.ndarray,"explicit ndarray")
    return _pcm(x)
def masks_validate(masks,n):
    need(n%NFFT==0 and type(masks) is list and len(masks)<=16,"bounded block mask")
    prev=set()
    for row in masks:
        need(type(row) is list and len(row)==3 and all(type(v) is int for v in row),"integer mask")
        a,b,k=row
        need(1<=a<b<n//NFFT and b-a<=3 and 5<=k<=80,"bounded interior mask")
        for j in range(a-1,b+1):
            need((j,k) not in prev,"overlapping or missing neighbor")
        for j in range(a,b):prev.add((j,k))
    # Check both directions regardless of input order.
    for a,b,k in masks:
        need((a-1,k) not in prev and (b,k) not in prev,"observed neighbor")
    return copy.deepcopy(masks)
def recipe(cap,p,x,profile):
    need(cap in CAPS and type(p) is dict,"capability/recipe")
    if cap==ALIASES[0]:
        need(p=={"event_frames":9600} and len(x)%9600==0,"complete diagnostic grid")
    elif cap==ALIASES[1]:
        need(set(p)=={"mode"} and p["mode"] in ("STATIONARY","NONSTATIONARY"),"noise mode")
        pcm(profile);need(len(profile)==len(x) and len(x)>=48000,"matched-length independent noise profile")
        if p["mode"]=="NONSTATIONARY":need(len(x)%48000==0,"whole one-second profile strata")
    elif cap==ALIASES[2]:
        need(set(p)=={"threshold"} and type(p["threshold"]) in (float,int) and .05<=p["threshold"]<=.95,"clip threshold")
        need(np.max(abs(x))<=p["threshold"]+1e-6,"threshold inconsistent")
    elif cap==ALIASES[3]:need(p=={"mode":"AUTO_SHORT"},"click route")
    else:
        need(set(p)=={"mode","masks"} and p["mode"] in ("EXPLICIT","ESTIMATED"),"spectral route")
        masks_validate(p["masks"],len(x))
        if p["mode"]=="ESTIMATED":need(p["masks"]==[],"estimated route has no oracle mask")
    if cap!=ALIASES[1]:need(profile is None,"unexpected reference")
    return copy.deepcopy(p)
def binding(x,cap,p,profile,authority_ref):
    pcm(x);p=recipe(cap,p,x,profile)
    need(type(authority_ref) is str and bool(authority_ref),"explicit authority")
    return dict(scope=SCOPE,capability=cap,pcm_sha256=sha(x),profile_sha256=sha(profile) if profile is not None else None,
                clock=dict(sample_rate_hz=48000,frame_count=len(x),source_channels=1),recipe=p,
                authority_ref=authority_ref,resources=copy.deepcopy(LIMITS))
def short_clicks(x):
    v=x.astype(float);res=v-median_filter(v,size=19,mode="nearest")
    return old._runs((abs(res)>.35)&(abs(v)>.55))
def clip_plateaus(x):
    v=x.astype(float)
    eq=(abs(np.diff(v))<=1e-7)&(abs(v[:-1])>.3)
    return [(a,b+1) for a,b in old._runs(eq) if b-a>=2]
def estimate_masks(x):
    need(len(x)%NFFT==0,"complete spectral blocks")
    z=abs(np.fft.rfft(x.reshape(-1,NFFT).astype(float),axis=1))
    out=[]
    for k in range(5,81):
        mag=z[:,k]
        for a,b in old._runs(mag<.5):
            if 1<=a<b<len(mag) and b-a<=3 and min(mag[a-1],mag[b])>=8 and abs(mag[a-1]-mag[b])<=.2*max(mag[a-1],mag[b]):
                out.append([a,b,k])
    return masks_validate(out,len(x))
def diagnose_window(x):
    flags=[]
    # Repeated peaks at the same absolute level, or long plateaus, support clipping.
    # A lone short flat impulse does not establish clipping.
    plateaus=clip_plateaus(x)
    levels={}
    for a,b in plateaus:levels.setdefault(round(abs(float(x[a])),5),[]).append((a,b))
    clipping=[r for group in levels.values() if len(group)>=3 for r in group]
    clipping=sorted(set(clipping+[r for r in plateaus if r[1]-r[0]>8]))
    if clipping:flags.append("CLIPPING")
    # Plateau-associated innovations are not independent clicks.
    clicks=[(a,b) for a,b in short_clicks(x) if b-a<=8 and
            not any(a<d+9 and c-9<b for c,d in clipping)]
    if clicks:flags.append("CLICK")
    # Broadband noise evidence uses only whole intact blocks. If insufficient
    # context, do not assert another class from corrupted samples.
    safe=np.ones(len(x)//NFFT,dtype=bool)
    for a,b in clipping+clicks:
        safe[a//NFFT:(b-1)//NFFT+1]=False
    z=np.fft.rfft(x.reshape(-1,NFFT).astype(float),axis=1)
    f=np.fft.rfftfreq(NFFT,1/48000)
    if np.count_nonzero(safe)>=3:
        v=z[safe];e=np.mean(abs(v[:,f>2000])**2,axis=1)
        frac=float(np.sum(abs(v[:,f>2000])**2)/max(np.sum(abs(v)**2),1e-15))
        if frac>.035:
            flags.append("NONSTATIONARY_NOISE" if float(max(e))/max(float(min(e)),1e-12)>5 else "STATIONARY_NOISE")
        else:
            # Only use fully intact neighborhoods for spectral loss evidence.
            # A dropout accompanied by broadband noise is not independently
            # resolved by this limited estimator.
            try:
                masks=estimate_masks(x)
            except ValueError:
                return "AMBIGUOUS"
            if any(np.all(safe[a-1:b+1]) for a,b,k in masks):flags.append("SPECTRAL_DROPOUT")
    return flags[0] if len(flags)==1 else ("AMBIGUOUS" if flags else "CLEAN_OR_UNRESOLVED")
def diagnose(x):
    return [dict(start=k,stop=k+9600,kind=diagnose_window(x[k:k+9600])) for k in range(0,len(x),9600)]
def noise(x,profile,mode):
    if float(np.mean(profile.astype(float)**2))<=1e-12:return x.copy(),{"reason":"ZERO_PROFILE","strata":[]}
    if mode=="STATIONARY":
        y,r=old.reduce_stationary_noise(x,profile,explicit_dev=True)
        return y,{"strata":[r]}
    y=np.zeros(len(x),float);weight=np.zeros(len(x),float);receipts=[]
    fade=512
    for a in range(0,len(x),48000):
        b=a+48000;l=max(0,a-fade);r=min(len(x),b+fade)
        seg,q=old.reduce_stationary_noise(x[l:r],profile[l:r],explicit_dev=True)
        w=np.ones(r-l)
        if l<a:w[:a-l]=np.linspace(0,1,a-l)
        if r>b:w[-(r-b):]=np.linspace(1,0,r-b)
        y[l:r]+=seg*w;weight[l:r]+=w
        receipts.append(dict(support=[l,r],receipt=q))
    need(np.min(weight)>0,"overlap coverage")
    return y/weight,{"strata":receipts,"crossfade_frames":fade}
def declip(x,p):
    runs=old._runs(abs(x)>=np.float32(p["threshold"]))
    if any(a<2 or b+1>=len(x) or b-a>64 for a,b in runs):
        return x.copy(),{"abstain":"UNREPAIRABLE_LONG_OR_EDGE_PLATEAU","runs":len(runs)}
    y,q=old.repair_clipping(x,p["threshold"],explicit_dev=True)
    if q["skipped_runs"]:return x.copy(),{"abstain":"UNSAFE_INTERPOLATION","legacy":q}
    return y,{"legacy":q}
def declick(x):
    runs=short_clicks(x)
    if not runs:return x.copy(),{"estimated_runs":[]}
    if len(runs)>1024 or any(a<2 or b>len(x)-2 or b-a>8 or (i>0 and a-runs[i-1][1]<4) for i,(a,b) in enumerate(runs)):
        return x.copy(),{"abstain":"UNSUPPORTED_CLICK_SUPPORT","estimated_runs":[list(q) for q in runs]}
    y,q=old.repair_clicks(x,[list(r) for r in runs],explicit_dev=True)
    if q["skipped_runs"]:return x.copy(),{"abstain":"UNSAFE_INTERPOLATION","legacy":q}
    return y,{"estimated_runs":[list(r) for r in runs],"legacy":q}
def spectral(x,masks,method="INTERPOLATE"):
    masks=masks_validate(masks,len(x));y=x.copy()
    if not masks:return y,{"masks":[],"observed_bin_residual":0.,"outside_exact":True}
    z=np.fft.rfft(x.reshape(-1,NFFT).astype(float),axis=1);v=z.copy();valid=np.ones(z.shape,dtype=bool)
    for a,b,k in masks:
        valid[a:b,k]=False
        if method=="INTERPOLATE":
            for j in range(a,b):v[j,k]=z[a-1,k]+(z[b,k]-z[a-1,k])*(j-a+1)/(b-a+1)
        elif method=="AR16":
            if a<2:return x.copy(),{"abstain":"INSUFFICIENT_AR_CONTEXT","masks":masks}
            history=x[(a-2)*NFFT:a*NFFT].astype(float);order=16
            X=np.lib.stride_tricks.sliding_window_view(history,order+1)
            mat=X[:,:order];target=X[:,order]
            coeff=np.linalg.solve(mat.T@mat+1e-6*np.eye(order),mat.T@target)
            buf=list(history[-order:])
            for _ in range((b-a)*NFFT):
                q=float(np.dot(coeff,buf[-order:]))
                if not np.isfinite(q) or abs(q)>1:return x.copy(),{"abstain":"UNSTABLE_AR","masks":masks}
                buf.append(q)
            predicted=np.fft.rfft(np.asarray(buf[order:]).reshape(-1,NFFT),axis=1)
            v[a:b,k]=predicted[:,k]
        else:raise ValueError("unknown spectral method")
    changed=sorted(set(j for a,b,k in masks for j in range(a,b)))
    for j in changed:y[j*NFFT:(j+1)*NFFT]=np.fft.irfft(v[j],n=NFFT).astype("<f4")
    actual=np.fft.rfft(y.reshape(-1,NFFT).astype(float),axis=1)
    residual=float(np.linalg.norm((actual-z)[valid])/max(np.linalg.norm(z[valid]),1e-12))
    outside=np.ones(len(x),dtype=bool)
    for j in changed:outside[j*NFFT:(j+1)*NFFT]=False
    need(np.array_equal(x[outside],y[outside]) and residual<=1e-4,"observed support consistency")
    return y,{"masks":masks,"observed_bin_residual":residual,"outside_exact":True,"method":method}
def render(x,cap=None,p=None,*,profile=None,authority_ref=None,authorize=None):
    pcm(x)
    if cap is None and p is None:
        need(profile is None,"no request reference")
        return old._receipt(x,x.copy(),"NO_CHANGE",run_status="NOT_RUN",scope=SCOPE,production_adoption=False)
    q=binding(x,cap,p,profile,authority_ref)
    try:allowed=callable(authorize) and authorize(copy.deepcopy(q)) is True
    except Exception:allowed=False
    need(allowed,"scope or authority unresolved")
    if cap==ALIASES[0]:y=x.copy();detail={"diagnoses":diagnose(x)}
    elif cap==ALIASES[1]:y,detail=noise(x,profile,p["mode"])
    elif cap==ALIASES[2]:y,detail=declip(x,p)
    elif cap==ALIASES[3]:y,detail=declick(x)
    else:
        masks=p["masks"] if p["mode"]=="EXPLICIT" else estimate_masks(x)
        y,detail=spectral(x,masks);detail["mask_source"]=p["mode"]
    same=np.array_equal(x,y.astype("<f4"))
    route="DIAGNOSED" if cap==ALIASES[0] else ("ABSTAIN" if "abstain" in detail else ("NO_CHANGE" if same else "L1_REPAIR"))
    return old._receipt(x,y,route,scope=SCOPE,capability=cap,recipe=copy.deepcopy(p),reference_sha256=q["profile_sha256"],
                        run_status="DIAGNOSED" if cap==ALIASES[0] else ("NOT_RUN" if same else "RENDERED"),detail=detail,
                        professional_quality="NOT_ASSESSED",production_adoption=False,execution_authority=False)
def describe(index,cap):
    import acu_contract as a
    import technical_registry as r
    need(cap in CAPS,"capability")
    c=r.query(index,CAPS[cap]);im=c[IMPL]
    need(c[CAPS[cap]]["title"]==cap and c[CAPS[cap]]["state"]=="LIMITED" and im["state"]=="LIMITED" and im["scope"]==SCOPE,"registry scope")
    d=dict(format=a.FORMAT,capability_id=cap,contract_version="0.1.0",implementation_id=IMPL,implementation_version="1.0.0",
           implementation_pin=a.digest(im),registry_sha256=r.sha(r.canonical(index)),qualification_ref="C02:L1",qualification_state="LIMITED",
           problem="Explicit bounded repair or unchanged-audio diagnostic receipt "+cap,when="Separately admitted synthetic mono48k and exact control/reference",
           not_when="Real-source execution, natural defect inference, unbounded repair or production",
           input_roles=["source","reference","target"] if cap==ALIASES[1] else ["source","target"],output_kind="audio",
           parameters={"recipe_revision":dict(unit="count",minimum=1,maximum=1,default=1)},
           applicability_refs=["C02:L1","A04:C02"],license_ref="C02:private-project-reuse",requirements_ref="C02:numpy-scipy-pinned",
           evidence_refs=["C02:L1"],experience_refs=["X44","C02:L1"],latency_policy="MEASURED",clock_policy="IDENTITY",budget_limits=copy.deepcopy(LIMITS),bypass_policy="NO_CHANGE")
    a.descriptor(d);return d
