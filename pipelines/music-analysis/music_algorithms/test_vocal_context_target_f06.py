"""F06 fixed synthetic notes, separate evaluator labels; actual shared renderer."""
import json,os,time,resource,unittest
from pathlib import Path
import numpy as np
from scipy.signal import hilbert
from . import vocal_context_target_f06 as m
CLAIM="F06:claim:7600663242"
ROWS=[
([60,62,64,67,69],[0]*5,"NONE"),
([60,62,64,67,69],[0]*5,"NONE"),
([60,62,62,67,69],[0,0,50,0,0],"NONE"),
([60,64,64,67,69],[0,0,-50,0,0],"NONE"),
([60,62,62,67,69],[0,0,50,0,0],"VIBRATO"),
([60,62,63,67,69],[0,0,-50,0,0],"GLIDE")]
def fixture(i):
    notes,offset,kind=ROWS[i];x=np.zeros(216000,dtype="<f4");supports=[];truth=[]
    t=np.arange(38400)/48000;env=np.ones(len(t));env[:960]=np.linspace(0,1,960);env[-960:]=env[:960][::-1]
    for j,(n,c) in enumerate(zip(notes,offset)):
        e=np.zeros(len(t))
        if j==2:
            if kind=="VIBRATO":e=20*np.sin(2*np.pi*5*t)
            elif kind=="GLIDE":e=30*(t-.4)/.4
        intended=m.hz(n)*2**(e/1200);f=intended*2**(c/1200)
        a=j*43200;b=a+38400;x[a:b]=(.25*env*np.cos(2*np.pi*np.cumsum(f)/48000)).astype("<f4");supports.append([a,b]);truth.append(intended)
    return x,supports,truth
def measure(x,a,b):
    # independent evaluator, fixed 20ms phase window inside protected render.
    z=np.unwrap(np.angle(hilbert(x[a:b].astype(float))))/(2*np.pi)
    ticks=np.arange(9600,b-a-9600,480)
    return ticks,(z[ticks+480]-z[ticks-480])*50
def score(x,y,supports,truth,notes,off,receipt):
    out=[];outside=np.ones(len(x),bool)
    for j,((a,b),ref) in enumerate(zip(supports,truth)):
        ticks,f=measure(x,a,b);_,g=measure(y,a,b)
        target=np.array([np.mean(ref[k-479:k+481]) for k in ticks])
        before=1200*np.log2(f/target);after=1200*np.log2(g/target)
        br=float(np.sqrt(np.mean((before-np.median(before))**2)));ar=float(np.sqrt(np.mean((after-np.median(after))**2)))
        n=receipt["notes"][j] if receipt["notes"] else {};changed=not np.array_equal(x[a:b],y[a:b]);outside[a:b]=False
        out.append(dict(note=j,target_midi=notes[j],injected_offset_cents=off[j],before_median_abs_cents=float(np.median(abs(before))),after_median_abs_cents=float(np.median(abs(after))),before_centered_rmse_cents=br,after_centered_rmse_cents=ar,contour_delta_cents=ar-br,changed=changed,selected_target=n.get("target_midi"),state=n.get("state","NOT_RUN"),target_match=(abs(n["target_midi"]-notes[j])<=.5 if n.get("target_midi") is not None else None)))
    assert np.array_equal(x[outside],y[outside]) and len(x)==len(y)
    return dict(notes=out,protected_gaps_exact=True,geometry_exact=True,changed_notes=sum(n["changed"] for n in out),correct_note_interventions=sum(n["changed"] and n["injected_offset_cents"]==0 for n in out))
def panel():
    rows=[];difference=0;renders=0
    for i,(notes,offset,kind) in enumerate(ROWS):
        x,supports,truth=fixture(i);inp=m.sha(x);routes={}
        for route in [None,"NEAREST","LOCAL","CONTEXT"]:
            if i==0 and route is not None:continue
            q=m.binding(x,supports,CLAIM,route) if route else None
            st=time.monotonic();c=time.process_time();y,r=m.run(x,supports,route,authority_ref=CLAIM,authorize=lambda a:a==q)
            wall=time.monotonic()-st;cpu=time.process_time()-c;rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
            assert wall<=30 and rss<=536870912 and m.sha(x)==inp
            s=score(x,y,supports,truth,notes,offset,r)
            routes[route or "NO_CHANGE"]=dict(receipt=r,score=s,wall_seconds=wall,cpu_seconds=cpu,peak_rss_bytes=rss,rtf=wall/(len(x)/48000))
        if i>=1:
            a=routes["CONTEXT"];b=routes["LOCAL"];difference+=sum((u["state"],u["target_midi"])!=(v["state"],v["target_midi"]) for u,v in zip(a["receipt"]["notes"],b["receipt"]["notes"]))
            renders+=a["score"]["changed_notes"]
            assert a["score"]["correct_note_interventions"]==0
            if i==1:assert a["score"]["changed_notes"]==0
        rows.append(dict(id=i+1,role=["CLEAN_NO_REQUEST","CLEAN_EXPLICIT","POSITIVE_A","POSITIVE_B","ADVERSE_EXPRESSION","ADVERSE_AMBIGUITY"][i],input_sha256=inp,supports=supports,truth_midi=notes,injected_offsets=offset,expression=kind,routes=routes))
    summary=dict(rows=[[r["id"],{k:[v["score"]["changed_notes"],[(n["state"],n["selected_target"],round(n["after_median_abs_cents"],3),round(n["contour_delta_cents"],3)) for n in v["score"]["notes"] if n["injected_offset_cents"]]] for k,v in r["routes"].items()}] for r in rows],method_specific_differences=difference,context_actual_renders=renders)
    print("F06_PANEL",json.dumps(summary),flush=True)
    assert difference>0 and renders>0
    return dict(format="audio-kg-r42-f06-t3/1",scope=m.SCOPE,pack="#413@7600641815",claim="#413@7600663242",method_id="F06-M01",rows=rows,method_specific_differences=difference,context_actual_renders=renders,
                renderer_pins=["38cfd88e7847e14dde95aa8b0369cd754ce3fe28","b664eb38d45cd7e23b8ea78156070204b2c02b71"],numpy=np.__version__,scipy=__import__("scipy").__version__,
                T3="ACTUAL_SYNTHETIC",T4="NOT_RUN",T5="NOT_QUALIFIED",natural_quality="NOT_ASSESSED",author_reproduction=False,production_adoption=False,source_free=True)
class Tests(unittest.TestCase):
    def test_actual(self):
        q=panel()
        if os.environ.get("F06_EVIDENCE"):Path(os.environ["F06_EVIDENCE"]).write_text(json.dumps(q,sort_keys=True,indent=2,allow_nan=False)+"\n")
    def test_bounds_and_authority(self):
        x,s,_=fixture(2);q=m.binding(x,s,CLAIM,"CONTEXT")
        for f in (None,lambda _:False,lambda _:1,lambda _:(_ for _ in ()).throw(RuntimeError()),lambda a:a=={**q,"pcm_sha256":"0"*64},lambda a:a=={**q,"resources":{**q["resources"],"gpu_bytes":1}}):
            with self.assertRaises(ValueError):m.run(x,s,"CONTEXT",authority_ref=CLAIM,authorize=f)
        for bad in ([],[[0,38400]]*257,[[0,38400],[38000,76000]],[[0,True]],[[0,100]]):
            with self.assertRaises(ValueError):m.run(x,bad)
        for bad in (x.astype(float),np.full(len(x),np.nan,dtype="<f4")):
            with self.assertRaises(ValueError):m.run(bad,s)
        # Exact tie: distinct paths, explicit per-note margin zero, abstention.
        o=[dict(center_midi=62.5)]
        n,meta=m.infer(o,"CONTEXT");self.assertEqual(n[0]["state"],"ABSTAIN_AMBIGUOUS")
        z=np.zeros(38400,dtype="<f4");q=m.binding(z,[[0,len(z)]],CLAIM,"CONTEXT");y,r=m.run(z,[[0,len(z)]],"CONTEXT",authority_ref=CLAIM,authorize=lambda a:a==q)
        self.assertTrue(np.array_equal(z,y));self.assertEqual(r["notes"][0]["state"],"ABSTAIN_UNVOICED")
if __name__=="__main__":unittest.main(verbosity=2)
