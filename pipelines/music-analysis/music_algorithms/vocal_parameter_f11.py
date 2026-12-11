"""F11 demand gate: bounded deterministic parameter search over accepted C01 EQ.
No frontier model, new renderer, implicit targets or production authority.
"""
import copy,math
import numpy as np
from scipy.optimize import least_squares
from scipy.signal import resample_poly
from . import vocal_production_l1 as m
SCOPE="R42_F11_DEMAND_SYNTHETIC_ONLY"
FREQS=(250,500,1000,2000,4000,8000)
CAP=m.ALIASES[0]
N=96000
LIMITS=dict(cpu_threads=1,gpu_bytes=0,memory_bytes=1073741824,disk_bytes=0,timeout_seconds=120,max_optimizer_calls=48)
GATES=dict(shape_rmse_db=.6,rms_mismatch_db=.35,dynamic_ratio_error_db=.25,max_peak_dbtp=-1.,min_bypass_improvement=.2)
def validate(x):
    m.pcm(x);m.need(len(x)==N,"fixed two-second scope")
def binding(x,reference,authority_ref):
    validate(x);validate(reference)
    m.need(type(authority_ref) is str and bool(authority_ref),"explicit authority")
    return dict(scope=SCOPE,source_sha256=m.sha(x),reference_sha256=m.sha(reference),clock=dict(sample_rate_hz=48000,frames=N,channels=1),authority_ref=authority_ref,capability=CAP,centers=[1000,4000],q=1.,gain_bounds=[-6,6],limits=copy.deepcopy(LIMITS),gates=copy.deepcopy(GATES))
def measure(x):
    validate(x);z=x.astype(float)
    amps=[]
    rms=[]
    for start in (0,48000):
        a=start+4800;b=start+43200
        seg=z[a:b];t=np.arange(a,b)/48000
        amps.append([float(2*abs(np.dot(seg,np.exp(-2j*np.pi*f*t)))/len(seg)) for f in FREQS])
        rms.append(float(np.sqrt(np.mean(seg*seg))))
    return dict(amplitudes=amps,rms=float(np.sqrt(np.mean(z*z))),half_rms=rms)
def db(x):return 20*np.log10(np.maximum(x,1e-12))
def shape(v):
    d=db(np.asarray(v["amplitudes"]));return d-d.mean(axis=1,keepdims=True)
def residual(v,target):
    a=shape(v)-shape(target)
    return np.r_[a.ravel(),float(db(v["rms"])-db(target["rms"]))]
def score(x,y,ref):
    v=measure(y);t=measure(ref)
    peak=float(np.max(abs(resample_poly(y.astype(float),8,1,window=("kaiser",8.)))))
    return dict(shape_rmse_db=float(np.sqrt(np.mean((shape(v)-shape(t))**2))),rms_mismatch_db=float(abs(db(v["rms"])-db(t["rms"]))),dynamic_ratio_error_db=float(abs((db(v["half_rms"][1])-db(v["half_rms"][0]))-(db(t["half_rms"][1])-db(t["half_rms"][0])))),peak_dbtp=float(db(peak)),finite=bool(np.isfinite(y).all()),frames_exact=len(x)==len(y),identity=bool(np.array_equal(x,y)),output_sha256=m.sha(y))
def passes(s,base):
    return (s["shape_rmse_db"]<=GATES["shape_rmse_db"] and s["rms_mismatch_db"]<=GATES["rms_mismatch_db"] and s["dynamic_ratio_error_db"]<=GATES["dynamic_ratio_error_db"] and s["peak_dbtp"]<=GATES["max_peak_dbtp"] and s["finite"] and s["frames_exact"] and s["shape_rmse_db"]<=base["shape_rmse_db"]*(1-GATES["min_bypass_improvement"]))
def run(x,reference=None,*,authority_ref=None,authorize=None):
    validate(x)
    def out(y,state,**kw):
        return y,dict(scope=SCOPE,state=state,input_sha256=m.sha(x),output_sha256=m.sha(y),professional_quality="NOT_ASSESSED",production_adoption=False,execution_authority=False,**kw)
    if reference is None:return out(x.copy(),"NO_CHANGE")
    q=binding(x,reference,authority_ref)
    try:ok=callable(authorize) and authorize(copy.deepcopy(q)) is True
    except Exception:ok=False
    m.need(ok,"exact source/target search admission")
    v,t=measure(x),measure(reference)
    base=score(x,x,reference)
    if min(np.asarray(v["amplitudes"])[:,[2,4]].ravel())<=1e-6 or min(np.asarray(t["amplitudes"]).ravel())<=1e-6:
        return out(x.copy(),"ABSTAIN_MISSING_ENERGY",bypass=base,reference_sha256=m.sha(reference),optimizer_calls=0)
    if np.array_equal(x,reference):
        return out(x.copy(),"NO_CHANGE",bypass=base,reference_sha256=m.sha(reference),optimizer_calls=0)
    calls=[]
    def render(g):
        g=[float(z) for z in g]
        p={"bands":[[1000,1,g[0]],[4000,1,g[1]]]}
        b=m.binding(x,CAP,p,authority_ref)
        # Fixed, already admitted source and explicit target. The search owns
        # only the two bounded gain coordinates; caller cannot supply code.
        return m.render(x,CAP,p,authority_ref=authority_ref,authorize=lambda r:r==b and q==binding(x,reference,authority_ref))
    initial=np.clip(np.mean(db(np.asarray(t["amplitudes"]))-db(np.asarray(v["amplitudes"])),axis=0)[[2,4]],-6,6)
    rule,rr=render(initial);rs=score(x,rule,reference)
    best=None
    feasible=(rs["shape_rmse_db"],rs["rms_mismatch_db"],-1,rule,rr,initial.tolist(),rs) if passes(rs,base) else None
    class Budget(Exception):pass
    def f(g):
        nonlocal best,feasible
        if len(calls)>=48:raise Budget()
        y,r=render(g);z=residual(measure(y),t);loss=float(np.dot(z,z))
        s=score(x,y,reference);ok=passes(s,base)
        calls.append(dict(gains=[float(i) for i in g],loss=loss,score=s,passes=ok,output_sha256=m.sha(y)))
        if ok:
            cand=(s["shape_rmse_db"],s["rms_mismatch_db"],len(calls)-1,y,r,[float(i) for i in g],s)
            if feasible is None or cand[:3]<feasible[:3]:feasible=cand
        if best is None or loss<best[0]:best=(loss,y,r,[float(i) for i in g])
        return z
    def jac(g):
        cols=[]
        for i in range(2):
            a=np.array(g,dtype=float);b=a.copy()
            a[i]=min(6.,a[i]+.01);b[i]=max(-6.,b[i]-.01)
            cols.append((f(a)-f(b))/(a[i]-b[i]))
        return np.column_stack(cols)
    status="CONVERGED"
    try:
        z=least_squares(f,initial,jac=jac,bounds=(-6,6),max_nfev=24,ftol=1e-7,xtol=1e-7,gtol=1e-7)
        status="CONVERGED" if z.success else "ITERATION_LIMIT"
    except Budget:status="CALL_BUDGET"
    m.need(best is not None,"no evaluated candidate")
    _,y,r,g=best;s=score(x,y,reference)
    unconstrained=dict(gains=g,render=r,score=s,passes=passes(s,base))
    chosen=-2
    if feasible is not None:_,_,chosen,y,r,g,s=feasible
    passed=feasible is not None
    return out(y if passed else x.copy(),"RENDERED" if passed else "ABSTAIN_UNSATISFIED",reference_sha256=m.sha(reference),bypass=base,rule=dict(gains=initial.tolist(),render=rr,score=rs,passes=passes(rs,base)),attempt=dict(gains=g,render=r,score=s,passes=passed),unconstrained=unconstrained,selected_trial=chosen,optimizer_status=status,optimizer_calls=len(calls),trials=calls)

