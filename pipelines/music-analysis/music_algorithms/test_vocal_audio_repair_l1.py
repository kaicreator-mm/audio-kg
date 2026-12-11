"""Fixed source-free C02 controls; scoring truth is never passed to candidate."""
import copy,json,os,time,resource,unittest
from pathlib import Path
import numpy as np
from . import vocal_audio_repair_l1 as m
from . import vocal_audio_repair as old
A=m.ALIASES;CLAIM="C02:claim:7600401111"
def f32(x):return x.astype("<f4")
def t(n):return np.arange(n)/48000
def mse(x,y,mask=None):
    z=x.astype(float)-y.astype(float)
    return float(np.mean(z*z if mask is None else z[mask]**2))
def db(x):return float(10*np.log10(max(float(x),1e-30)))
def improvement(x,y,clean,mask=None):return db(mse(x,clean,mask)/max(mse(y,clean,mask),1e-30))
def amp(x,f):
    return float(abs(np.dot(x.astype(float),np.exp(-2j*np.pi*f*t(len(x)))))*2/len(x))
def detect_fixture(i):
    rng=np.random.default_rng(42600+i);tt=t(9600);out=[]
    labels=["CLEAN"]*35 if i<2 else [k for k in m.KINDS for _ in range(5)]+["CLEAN"]*10
    rng.shuffle(labels)
    for k,label in enumerate(labels):
        ph=.13*i+.07*k;x=.09*np.sin(2*np.pi*500*tt+ph)+.04*np.sin(2*np.pi*1000*tt+ph)
        if label=="CLEAN" and k%3==0:x*=np.minimum(tt/.02,1)
        elif label=="STATIONARY_NOISE":x+=rng.normal(0,.045+.003*i,len(x))
        elif label=="NONSTATIONARY_NOISE":x+=rng.normal(0,1,len(x))*np.where((tt>.07)&(tt<.13),.09+.005*i,.007)
        elif label=="CLIPPING":x=np.clip(.6*np.sin(2*np.pi*500*tt+ph),-.54,.54)
        elif label=="CLICK":x[4800:4803]=.85
        elif label=="SPECTRAL_DROPOUT":x[3*960:6*960]-=.04*np.sin(2*np.pi*1000*tt[3*960:6*960]+ph)
        out.append(x)
    return f32(np.concatenate(out)),labels
def rows(cap):
    for i in range(6):
        explicit=i!=0;role=["CLEAN_NO_REQUEST","CLEAN_EXPLICIT","POSITIVE_A","POSITIVE_B","ADVERSE_A","ADVERSE_B"][i]
        profile=None;truth={}
        if cap==A[0]:
            x,labels=detect_fixture(i);clean=x.copy();p={"event_frames":9600};truth={"labels":labels}
        elif cap==A[1]:
            tt=t(144000);clean=f32(.2*np.sin(2*np.pi*220*tt)+.08*np.sin(2*np.pi*440*tt))
            scales=[[0]*3,[0]*3,[.045]*3,[.06]*3,[.015,.09,.03],[.08,.012,.065]][i];sigma=np.repeat(scales,48000)
            x=f32(clean+np.random.default_rng(42610+i).normal(size=len(tt))*sigma)
            profile=f32(np.random.default_rng(42620+i).normal(size=len(tt))*sigma)
            p={"mode":"NONSTATIONARY" if i>=4 else "STATIONARY"};truth={"sigmas":scales}
        elif cap==A[2]:
            tt=t(96000);f=[440,600,440,600,880,40][i];av=.2 if i<2 else .6
            clean=f32(av*np.sin(2*np.pi*f*tt));th=float(np.float32([.54,.54,.54,.54,.42,.35][i]))
            x=f32(np.clip(clean,-th,th));p={"threshold":th};truth={"unrepairable":i==5}
        elif cap==A[3]:
            tt=t(96000);clean=f32(.3*np.sin(2*np.pi*(440 if i%2==0 else 600)*tt)*np.minimum(tt/.02,1));x=clean.copy()
            runs=[] if i<2 else [[16000,16000+[1,3,5,8][i-2]],[48000,48000+[1,3,5,8][i-2]]]
            for j,(a,b) in enumerate(runs):x[a:b]=.85 if j==0 else -.85
            p={"mode":"AUTO_SHORT"};truth={"runs":runs}
        else:
            tt=t(96000);ph=.13*i;clean=f32(.13*np.sin(2*np.pi*500*tt+ph)+.09*np.sin(2*np.pi*1000*tt+ph)+.04*np.sin(2*np.pi*1500*tt+ph));x=clean.copy()
            masks=[] if i<2 else [[*[[40,42],[40,43],[1,4],[96,99]][i-2],20]]
            for a,b,k in masks:x[a*960:b*960]=f32(clean[a*960:b*960]-.09*np.sin(2*np.pi*1000*tt[a*960:b*960]+ph))
            p={"mode":"ESTIMATED","masks":[]};truth={"masks":masks}
        yield i+1,role,x,clean,p,profile,explicit,truth
def timed(x,cap,p,profile,explicit):
    q=m.binding(x,cap,p,profile,CLAIM)
    st=time.monotonic();c=time.process_time()
    y,r=m.render(x,cap if explicit else None,p if explicit else None,profile=profile if explicit else None,authority_ref=CLAIM,authorize=lambda a:a==q)
    dt=time.monotonic()-st;ct=time.process_time()-c;rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    assert dt<=120 and rss<=1073741824
    return y,dict(render=r,wall_seconds=dt,cpu_seconds=ct,peak_rss_bytes=rss,input_duration_seconds=len(x)/48000,real_time_factor=dt/(len(x)/48000),cleanup="IN_MEMORY_NO_ARTIFACT_WRITES")
def baseline(cap,x,p,profile,truth):
    if cap==A[0]:return x.copy(),{"status":"LEGACY_NO_CLASSIFIER"}
    if cap==A[1]:
        if not np.any(profile):return x.copy(),{"status":"ZERO_PROFILE"}
        return old.reduce_stationary_noise(x,profile,explicit_dev=True)
    if cap==A[2]:return old.repair_clipping(x,p["threshold"],explicit_dev=True)
    if cap==A[3]:
        return old.repair_clicks(x,truth["runs"],explicit_dev=True) if truth["runs"] else (x.copy(),{"status":"NO_ORACLE_CLICKS"})
    return m.spectral(x,truth["masks"],"AR16")
def score(cap,x,y,clean,p,truth,explicit,r):
    z=dict(identity=bool(np.array_equal(x,y)),frames_exact=len(x)==len(y),finite=bool(np.isfinite(y).all()),peak=float(np.max(abs(y))))
    detail=r.get("detail",{})
    if cap==A[0]:
        pred=[q["kind"] for q in detail.get("diagnoses",[])] if explicit else ["NOT_RUN"]*len(truth["labels"])
        labels=truth["labels"];counts={}
        for k in m.KINDS:
            counts[k]=dict(tp=sum(a==k and b==k for a,b in zip(labels,pred)),fp=sum(a!=k and b==k for a,b in zip(labels,pred)),fn=sum(a==k and b!=k for a,b in zip(labels,pred)),tn=sum(a!=k and b!=k for a,b in zip(labels,pred)))
        z.update(predictions=pred,counts=counts,clean_fp=sum(a=="CLEAN" and b in m.KINDS for a,b in zip(labels,pred)),clean_count=sum(a=="CLEAN" for a in labels))
        ok=z["identity"] and len(pred)==len(labels)
    elif cap==A[1]:
        if not any(truth["sigmas"]):ok=z["identity"];z.update(improvement_db=None,target_max_change_db=0.,strata=[])
        else:
            val=improvement(x,y,clean);changes=[];strata=[]
            for a in range(0,len(x),48000):
                l=a+4096;b=a+48000-4096
                strata.append(improvement(x[a:a+48000],y[a:a+48000],clean[a:a+48000]))
                for f in (220,440):changes.append(abs(2*db(amp(y[l:b],f)/max(amp(clean[l:b],f),1e-15))))
            z.update(improvement_db=val,target_max_change_db=max(changes),strata=strata)
            ok=val>=3 and max(changes)<=1
    elif cap in A[2:4]:
        mask=clean!=x;outside=bool(np.array_equal(x[~mask],y[~mask]))
        if not mask.any():ok=z["identity"];val=None
        elif cap==A[2] and truth["unrepairable"]:
            ok=z["identity"] and r.get("route")=="ABSTAIN";val=None
        else:
            val=100*(1-mse(y,clean,mask)/max(mse(x,clean,mask),1e-30));ok=val>=(20 if cap==A[2] else 80)
        z.update(mse_reduction_percent=val,outside_exact=outside,mask_samples=int(mask.sum()),unrepairable=truth.get("unrepairable",False))
        if cap==A[3] and explicit:ok=ok and detail.get("estimated_runs")==truth["runs"]
        ok=ok and outside
    else:
        masks=truth["masks"];support=np.zeros(len(x),bool)
        for a,b,k in masks:support[a*960:b*960]=True
        if not masks:val=None;ok=z["identity"]
        else:
            val=improvement(x,y,clean,support);ok=val>=3 and detail.get("masks")==masks and detail.get("observed_bin_residual",1)<=1e-4
        z.update(improvement_db=val,outside_exact=bool(np.array_equal(x[~support],y[~support])),observed_bin_residual=detail.get("observed_bin_residual"),masks=detail.get("masks",[]))
        ok=ok and z["outside_exact"]
    z["engineering_pass"]=bool(ok and z["frames_exact"] and z["finite"] and z["peak"]<=1)
    return z
def focused_controls():
    tt=t(9600)
    clean=f32(.09*np.sin(2*np.pi*500*tt)+.04*np.sin(2*np.pi*1000*tt))
    single=f32(np.clip(.6*np.sin(2*np.pi*500*tt),-.54,.54))
    compound=single.copy();compound[4800:4803]=.85
    out=[]
    for name,x,expected in [("CLEAN",clean,"CLEAN_OR_UNRESOLVED"),("SINGLE_CLIPPING",single,"CLIPPING"),("COMPOUND_CLIPPING_CLICK",compound,"AMBIGUOUS")]:
        p={"event_frames":9600};q=m.binding(x,A[0],p,None,CLAIM);before=m.sha(x)
        y,r=m.render(x,A[0],p,authority_ref=CLAIM,authorize=lambda a:a==q)
        actual=r["detail"]["diagnoses"]
        assert actual==[dict(start=0,stop=9600,kind=expected)],(name,actual)
        assert np.array_equal(x,y) and m.sha(x)==before and r["execution_authority"] is False and r["run_status"]=="DIAGNOSED"
        out.append(dict(id=name,expected=expected,actual=actual[0]["kind"],input_sha256=before,output_sha256=m.sha(y),unchanged=True,execution_authority=False))
    return out
def panel():
    all_units=[];failed=[];gap=[]
    for cap in A:
        entries=[]
        # Baselines are executed before the single predeclared nonstationary adaptation.
        seeds=[]
        for fid,role,x,clean,p,profile,explicit,truth in rows(cap):
            start=time.monotonic();c=time.process_time();b,br=baseline(cap,x,p,profile,truth)
            bs=score(cap,x,b,clean,p,truth,explicit,{"detail":br,"route":br.get("route")})
            bt=time.monotonic()-start;bc=time.process_time()-c
            seeds.append((fid,role,x,clean,p,profile,explicit,truth,b,br,bs,bt,bc))
        if cap==A[1]:
            gap=[dict(id=q[0],strata=q[10]["strata"]) for q in seeds if q[0]>=5 and max(q[10]["strata"])-min(q[10]["strata"])>1]
            assert gap,"no measured nonstationary weakness"
        for fid,role,x,clean,p,profile,explicit,truth,b,br,bs,bt,bc in seeds:
            inp=m.sha(x);y,rr=timed(x,cap,p,profile,explicit)
            cs=score(cap,x,y,clean,p,truth,explicit,rr["render"])
            assert m.sha(x)==inp and rr["render"]["input_sha256"]==inp and rr["render"]["output_sha256"]==m.sha(y)
            if fid<=2 and not cs["identity"]:cs["engineering_pass"]=False
            if not cs["engineering_pass"]:failed.append([cap,fid,cs])
            extra=None
            if cap==A[4] and explicit:
                oracle={"mode":"EXPLICIT","masks":truth["masks"]}
                yo,ro=timed(x,cap,oracle,None,True)
                so=score(cap,x,yo,clean,oracle,truth,True,ro["render"])
                extra=dict(receipt=ro,score=so)
                if not so["engineering_pass"] or not np.array_equal(yo,y):failed.append([cap,fid,"oracle/estimated mismatch",so])
            entries.append(dict(id=fid,role=role,input_sha256=inp,clean_scoring_sha256=m.sha(clean),profile_sha256=m.sha(profile) if profile is not None else None,
                recipe=p,truth=truth,explicit=explicit,bypass=score(cap,x,x,clean,p,truth,explicit,{}),
                baseline=dict(output_sha256=m.sha(b),receipt=br,score=bs,wall_seconds=bt,cpu_seconds=bc),
                candidate=dict(receipt=rr,score=cs),oracle=extra))
        agg={}
        if cap==A[0]:
            for k in m.KINDS:
                q={v:sum(r["candidate"]["score"]["counts"][k][v] for r in entries) for v in ("tp","fp","tn","fn")}
                q.update(precision=q["tp"]/max(q["tp"]+q["fp"],1),recall=q["tp"]/max(q["tp"]+q["fn"],1))
                assert q["tp"]+q["fn"]==20 and q["tn"]+q["fp"]==190
                if q["precision"]<.8 or q["recall"]<.8:failed.append([cap,k,q])
                agg[k]=q
            # Default no-request row retained, but detector FP rate is on executed clean opportunities only.
            cleanrows=entries[1:];fp=sum(r["candidate"]["score"]["clean_fp"] for r in cleanrows);n=sum(r["candidate"]["score"]["clean_count"] for r in cleanrows)
            agg["clean_false_positive"]=dict(fp=fp,opportunities=n,rate=fp/n)
            executed={}
            for k in m.KINDS:
                q={v:sum(r["candidate"]["score"]["counts"][k][v] for r in cleanrows) for v in ("tp","fp","tn","fn")}
                assert q["tp"]+q["fn"]==20 and q["tn"]+q["fp"]==155
                q.update(precision=q["tp"]/max(q["tp"]+q["fp"],1),recall=q["tp"]/max(q["tp"]+q["fn"],1))
                executed[k]=q
            agg["executed_only"]=dict(opportunities=175,default_not_run=35,per_class=executed)

            if fp/n>.05:failed.append([cap,"clean fp",fp,n])
        all_units.append(dict(capability=cap,rows=entries,aggregate=agg))
    print("C02_PANEL",json.dumps(dict(failed=failed,nonstationary_gap=gap,units=[[u["capability"],sum(r["candidate"]["score"]["engineering_pass"] for r in u["rows"]),u["aggregate"]] for u in all_units])),flush=True)
    return dict(format="audio-kg-r42-c02-l1/1",scope=m.SCOPE,task_pack="#426@7599954597",claim="#426@7599967061",
        required_units=A,fixture_rows=30,units=all_units,failed=failed,nonstationary_baseline_gap=gap,
        focused_pack="#426@7600388154",focused_claim="#426@7600401111",
        predecessor_head="a8708e69997b3e2f62a54d146ab30ddebe999704",predecessor_receipt_sha256="f520f508624e40f05cd0f38a09ac97df5b5f160ba05251cabab63011dfc3a263",
        compound_controls=focused_controls(),
        independent_replay="HOLD_PREDECESSOR_TOOL_SAFETY_BLOCK_NOT_RETRIED",

        prior_diagnostic_failure={"job":"job_01M9GVH7K300RQBGKGZKTV9363","exit":1,"clipping":{"tp":20,"fp":20,"precision":.5,"recall":1.0},"click":{"tp":0,"fp":1,"precision":0.0,"recall":0.0},"nonstationary":{"tp":19,"fn":1},"repair":"require repeated flat peaks or long plateau, isolated short innovation may be click; no fixture or threshold change"},
        baseline_pin="8c3dba9b489c7201bbe1ca8f2f79f8057eb0b9d5",repair="segment-adaptive noise profile with bounded overlap; same legacy Wiener",
        F09="SEPARATE_REQUIRED_RESEARCH_NOT_ADOPTED",X44="KNOWN_INJECTION_ONLY_RETAINED",professional_quality="NOT_ASSESSED",L2="NOT_CLAIMED",L3="NOT_CLAIMED",
        numpy=np.__version__,scipy=__import__("scipy").__version__,source_free=True,production_adoption=False,execution_authority=False,cleanup="temporary CPU sandbox removed by enclosing job")
class Tests(unittest.TestCase):
    def test_panel(self):
        q=panel()
        if os.environ.get("C02_EVIDENCE"):Path(os.environ["C02_EVIDENCE"]).write_text(json.dumps(q,sort_keys=True,indent=2,allow_nan=False)+"\n")
        self.assertEqual(q["failed"],[])
    def test_invalid_authority(self):
        _,_,x,_,p,pr,_,_=list(rows(A[1]))[2];q=m.binding(x,A[1],p,pr,CLAIM)
        for f in [None,lambda _:False,lambda _:1,lambda _:(_ for _ in ()).throw(RuntimeError()),lambda a:a=={**q,"profile_sha256":"0"*64},lambda a:a=={**q,"resources":{**q["resources"],"gpu_bytes":1}}]:
            with self.assertRaises(ValueError):m.render(x,A[1],p,profile=pr,authority_ref=CLAIM,authorize=f)
        for bad in [x.astype(float),x.reshape(2,-1),np.full(len(x),np.nan,dtype="<f4"),np.full(len(x),1.1,dtype="<f4")]:
            with self.assertRaises(ValueError):m.render(bad)
        for bad in [[[0,2,20]],[[2,6,20]],[[2,4,20],[4,5,20]],[[2,3,True]],[[2,3,20],[2,3,20]]]:
            with self.assertRaises(ValueError):m.render(x,A[4],{"mode":"EXPLICIT","masks":bad},authority_ref=CLAIM,authorize=lambda _:True)
        with self.assertRaises(ValueError):m.render(x,A[1],p,profile=pr[:-1],authority_ref=CLAIM,authorize=lambda _:True)
        with self.assertRaises(ValueError):m.render(x,A[4],{"mode":"ESTIMATED","masks":[[2,3,20]]},authority_ref=CLAIM,authorize=lambda _:True)
        y,r=m.render(x);self.assertTrue(np.array_equal(x,y));self.assertIsNot(x,y);self.assertEqual(r["run_status"],"NOT_RUN")
if __name__=="__main__":unittest.main(verbosity=2)
