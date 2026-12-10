"""F06-M01: bounded independent context-path inference, not author model reproduction.
Only source waveform and declared observed supports; no supplied score or target.
Existing explicit center/TD-PSOLA renderer reused under separate admitted binding.
"""
import copy,hashlib,math
import numpy as np
from scipy.signal import hilbert
from .vocal_note_center_correction import track_epochs,correct_center
SCOPE="R42_F06_T3_SYNTHETIC_ONLY"
LIMITS=dict(cpu_threads=2,gpu_bytes=0,memory_bytes=536870912,disk_bytes=0,timeout_seconds=30)
MARGIN=.30
def need(b,msg):
    if not b:raise ValueError(msg)
def sha(x):return hashlib.sha256(x.tobytes()).hexdigest()
def hz(m):return 440*2**((m-69)/12)
def midi(f):return 69+12*np.log2(f/440)
def check(x,supports):
    need(type(x) is np.ndarray and x.dtype==np.dtype("<f4") and x.ndim==1 and 4800<=len(x)<=1440000 and np.isfinite(x).all() and np.max(abs(x))<=1,"geometry")
    need(type(supports) is list and 1<=len(supports)<=256,"supports")
    last=0
    for v in supports:
        need(type(v) is list and len(v)==2 and all(type(k) is int for k in v),"integer support")
        a,b=v;need(last<=a<b<=len(x) and 24000<=b-a<=144000,"support bounds");last=b
def binding(x,supports,authority_ref,route):
    check(x,supports)
    need(type(authority_ref) is str and bool(authority_ref) and route in ("CONTEXT","LOCAL","NEAREST"),"explicit authority/route")
    return dict(scope=SCOPE,pcm_sha256=sha(x),clock=dict(rate=48000,frames=len(x),channels=1),supports=copy.deepcopy(supports),route=route,authority_ref=authority_ref,resources=copy.deepcopy(LIMITS))
def observe(x,a,b):
    z=hilbert(x[a:b].astype(float));phase=np.unwrap(np.angle(z))/(2*np.pi)
    k=np.arange(4800,b-a-4800+1,480)
    if k[-1]!=b-a-4800:k=np.r_[k,b-a-4800]
    f=(phase[k+480]-phase[k-480])*50
    if len(f)<12 or np.min(abs(z[k]))<.03 or not np.isfinite(f).all() or np.any((f<80)|(f>600)):
        return None
    p=midi(f);mid=float(np.median(p))
    if np.max(abs(p-mid))>.8:return None
    return dict(center_midi=mid,rows=np.column_stack([k+a,f]),f0=f,voiced=True)
def states(o,stable):
    if o is None:return [dict(center=None,target=None,cost=0.,edit=False)]
    m=o["center_midi"];distance=abs(m-round(m))
    q=[dict(center=m,target=None,cost=1.15*min(1.,(distance/.5)**2),edit=False)]
    if distance<=.10:return q
    for n in range(math.floor(m)-2,math.ceil(m)+3):
        d=abs(n-m)*100
        if 38<=d<=62:
            q.append(dict(center=float(n),target=n,cost=.45+.5*(d/50)**2+(.45 if n%12 not in stable else 0),edit=True))
    need(len(q)<=7,"candidate cap")
    return q
def trans(a,b):
    if a["center"] is None or b["center"] is None:return 0.
    d=abs(a["center"]-b["center"])
    return .55*(abs(d-round(d))/.5)**2+.01*min(d,12)**2
def path_search(ss):
    # k-best dynamic program, two distinct paths per terminal state; exact
    # per-note alternatives via forward/backward minimal costs.
    top=[[(v["cost"],[j])] for j,v in enumerate(ss[0])]
    fw=[np.asarray([v["cost"] for v in ss[0]])]
    for i in range(1,len(ss)):
        nt=[];cost=[]
        for j,v in enumerate(ss[i]):
            candidates=sorted((c+trans(ss[i-1][k],v)+v["cost"],p+[j]) for k,ls in enumerate(top) for c,p in ls)
            nt.append(candidates[:2]);cost.append(min(fw[-1][k]+trans(u,v)+v["cost"] for k,u in enumerate(ss[i-1])))
        top=nt;fw.append(np.asarray(cost))
    best=sorted(q for ls in top for q in ls)[:2]
    bw=[None]*len(ss);bw[-1]=np.zeros(len(ss[-1]))
    for i in range(len(ss)-2,-1,-1):
        bw[i]=np.array([min(trans(u,v)+v["cost"]+bw[i+1][j] for j,v in enumerate(ss[i+1])) for u in ss[i]])
    cost,chosen=best[0];margins=[]
    for i,k in enumerate(chosen):
        others=[float(fw[i][j]+bw[i][j]-cost) for j in range(len(ss[i])) if j!=k]
        margins.append(max(0.,min(others)) if others else None)
    return chosen,margins,dict(best_cost=float(cost),runner_up_cost=float(best[1][0]) if len(best)>1 else None,runner_up_path=best[1][1] if len(best)>1 else None)
def infer(obs,route):
    stable={round(q["center_midi"])%12 for q in obs if q is not None and abs(q["center_midi"]-round(q["center_midi"]))<=.10}
    ss=[states(o,stable) for o in obs]
    if route=="CONTEXT":chosen,margins,meta=path_search(ss)
    elif route=="LOCAL":
        chosen=[];margins=[];meta={}
        for q in ss:
            order=sorted(range(len(q)),key=lambda j:q[j]["cost"]);chosen.append(order[0]);margins.append(q[order[1]]["cost"]-q[order[0]]["cost"] if len(order)>1 else None)
    else:
        chosen=[];margins=[];meta={}
        for o,q in zip(obs,ss):
            n=round(o["center_midi"]) if o is not None else None
            chosen.append(next((j for j,v in enumerate(q) if v["target"]==n and v["edit"]),0));margins.append(None)
    out=[]
    for o,q,j,margin in zip(obs,ss,chosen,margins):
        v=q[j];state="ABSTAIN_UNVOICED" if o is None else ("NO_CHANGE" if abs(o["center_midi"]-round(o["center_midi"]))<=.10 else "ABSTAIN_AMBIGUOUS")
        target=None
        if v["edit"] and (route=="NEAREST" or (margin is not None and margin>=MARGIN)):
            state="PROPOSE_EDIT";target=v["target"]
        out.append(dict(state=state,target_midi=target,observed_midi=None if o is None else o["center_midi"],margin=margin,selected_state=j,candidates=q))
    return out,dict(stable_pitch_classes=sorted(stable),**meta)
def run(x,supports,route=None,*,authority_ref=None,authorize=None):
    check(x,supports)
    if route is None:return x.copy(),dict(scope=SCOPE,route="NO_CHANGE",state="NOT_RUN",input_sha256=sha(x),output_sha256=sha(x),notes=[],execution_authority=False)
    q=binding(x,supports,authority_ref,route)
    try:ok=callable(authorize) and authorize(copy.deepcopy(q)) is True
    except Exception:ok=False
    need(ok,"exact scope/authority unresolved")
    obs=[observe(x,a,b) for a,b in supports];notes,meta=infer(obs,route)
    y=x.copy()
    for (a,b),o,n in zip(supports,obs,notes):
        if n["state"]!="PROPOSE_EDIT":continue
        marks=track_epochs(x,o["rows"],a+4800,b-4800)
        if marks is None:n["state"]="ABSTAIN_EPOCHS";continue
        try:z,r=correct_center(x,marks,o["f0"],hz(n["target_midi"]),explicit_dev=True)
        except ValueError:n["state"]="ABSTAIN_RENDER";continue
        d=r["render"]
        if d["route"]=="NO_CHANGE":n["state"]="ABSTAIN_RENDER";n["renderer"]=r;continue
        start,stop=d["start"],d["stop"]
        need(a<=start<stop<=b and np.array_equal(x[:start],z[:start]) and np.array_equal(x[stop:],z[stop:]) and x[start]==z[start] and x[stop-1]==z[stop-1],"support")
        y[start:stop]=z[start:stop];n["state"]="RENDERED";n["renderer"]=r
    need(len(x)==len(y) and np.isfinite(y).all() and np.max(abs(y))<=1,"unsafe output")
    return y,dict(scope=SCOPE,route=route,state="ACTUAL",input_sha256=sha(x),output_sha256=sha(y),notes=notes,path=meta,execution_authority=False,professional_quality="NOT_ASSESSED")
