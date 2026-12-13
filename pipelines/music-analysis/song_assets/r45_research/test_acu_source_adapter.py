"""Actual E2/E3 witness: real existing renderer, plan, Store and Lifecycle."""
import copy,json,os,pathlib,platform,resource,sys,tempfile,time
import numpy as np
import scipy
import acu_source_adapter as a
import fixtures
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def run():
    results=[];started=time.monotonic()
    with tempfile.TemporaryDirectory(prefix="run-",dir=a.ROOT) as tmp:
        tmp=pathlib.Path(tmp);data=tmp/"sources";store=tmp/"store"
        data.mkdir(mode=0o700);store.mkdir(mode=0o700)
        t1,o1=fixtures.make(data,"timing",1);p1,o2=fixtures.make(data,"pitch",2)
        t2,o3=fixtures.make(data,"timing",3);bad,ob=fixtures.make(data,"pitch",4,True)
        t3,o4=fixtures.make(data,"timing",5)
        timing=a.SourceService("timing",data,store,{"a":t1,"b":t2,"c":t3})
        pitch=a.SourceService("pitch",data,store,{"p":p1,"bad":bad})
        require(timing.plan("a",t1["request"])["state"]=="EVALUATION_ONLY","real inherited plan")
        require(type(timing.store) is a.live.Store,"real Store")
        require(type(timing).plan is a.live.Service.plan,"actual inherited plan")
        def snap():
            return sorted((str(p.relative_to(store)),a.sha(p.read_bytes()) if p.is_file() else "dir") for p in store.rglob("*"))
        def record(name,v,expected):
            require(v["status"]==expected,name+" "+str(v))
            results.append(dict(name=name,expected=expected,actual=v))
            return v
        v=record("timing_actual",timing.execute("a",t1["request"]),"RENDERED")
        receipt,raw=timing.store.get(v["output_ref"])
        x=a.read_pcm(data,t1["control"]["source_sha256"]);y=np.frombuffer(raw,dtype="<f4")
        dst=o1["expected_anchor"];src=48000
        require(np.array_equal(x[src-240:src+241],y[dst-240:dst+241]),"actual protected shifted core")
        require(receipt["receipt"]["clock_map"]["target"]==[0,24000,49920,72000,a.N],"actual nominal map")
        require(receipt["source_clock_id"]!=receipt["output_clock_id"],"fresh output clock")
        results[-1]["independent_check"]=dict(anchor=dst,protected_core_exact=True,nominal_map_only=True,frames=len(y),max_sample_peak=float(np.max(np.abs(y))))
        v=record("pitch_actual",pitch.execute("p",p1["request"]),"RENDERED")
        _,raw=pitch.store.get(v["output_ref"]);y=np.frombuffer(raw,dtype="<f4")
        f=a.f0(y[34000:62000]);err=float(1200*np.log2(f/o2["expected_hz"]))
        require(abs(err)<=20,"synthetic pitch target error "+str(err))
        results[-1]["independent_check"]=dict(measured_hz=f,expected_hz=o2["expected_hz"],error_cents=err,frames=len(y),max_sample_peak=float(np.max(np.abs(y))))
        stable=snap()
        for name,mut in [
            ("wrong_source",lambda q:q["artifacts"]["source"].update(pcm_sha256="0"*64)),
            ("stale_clock",lambda q:q["artifacts"]["target"].update(clock_id="0"*64)),
            ("outside_support",lambda q:q["artifacts"]["target"].update(end_frame=a.N)),
            ("wrong_role",lambda q:q["artifacts"]["reference"].update(role="target")),
            ("stale_authority",lambda q:q.update(authority_ref="old:claim")),
            ("unknown_route",lambda q:q.update(route="unknown"))]:
            q=copy.deepcopy(t1["request"]);mut(q);v=timing.execute("a",q)
            require(v["status"] in ("REJECTED","BLOCKED") and not v["metrics"] and snap()==stable,name)
            results.append(dict(name=name,actual=v))
        # Grant-bound generated control deliberately has guide-as-scoring; reject pre-worker.
        leak=copy.deepcopy(t1);leak["control"]["scoring_sha256"]=leak["control"]["guide_sha256"]
        leak["request"]=a.request("timing",leak["control"]["source_sha256"],leak["control"]["guide_sha256"],leak["control"])
        ls=a.SourceService("timing",data,store,{"leak":leak})
        v=record("guide_as_scoring",ls.execute("leak",leak["request"]),"REJECTED")
        require(not v["metrics"] and snap()==stable,"guide leak side effect")
        for name,key,value in [("scoring_family_leak","scoring_family",t1["control"]["guide_family"]),
                                ("unsupported_runtime","runtime",dict(python="0.0.0",numpy="0.0.0",scipy="0.0.0"))]:
            malformed=copy.deepcopy(t1);malformed["control"][key]=value
            malformed["request"]=a.request("timing",malformed["control"]["source_sha256"],malformed["control"]["guide_sha256"],malformed["control"])
            ms=a.SourceService("timing",data,store,{"m":malformed})
            v=record(name,ms.execute("m",malformed["request"]),"REJECTED")
            require(not v["metrics"] and snap()==stable,name+" side effect")
        timing.enabled=False
        v=record("withdrawn_authority",timing.execute("a",t1["request"]),"BLOCKED")
        require(not v["metrics"] and snap()==stable,"withdrawn side effect");timing.enabled=True
        file=a.data_path(data,t2["control"]["source_sha256"]);original=file.read_bytes()
        try:
            file.write_bytes(b"\0"+original[1:]) if original[0]!=0 else file.write_bytes(b"\1"+original[1:])
            v=record("tampered_pcm",timing.execute("b",t2["request"]),"REJECTED")
            require(not v["metrics"] and snap()==stable,"tamper side effect")
        finally:file.write_bytes(original)
        v=record("actual_dsp_refusal",pitch.execute("bad",bad["request"]),"ROLLED_BACK")
        require(v["metrics"]["render_started"] and v["metrics"]["worker_exit"]!=0 and v["metrics"]["reaped"] and snap()==stable,"actual DSP refusal")
        lifecycle=a.Lifecycle();seen=[]
        def active(p,l):
            seen.append(p.pid);require(p.poll() is None,"worker not active");require(l.cancel(),"active cancel")
        v=record("actual_worker_cancel",timing.execute("b",t2["request"],lifecycle=lifecycle,on_started=active),"ROLLED_BACK")
        require(seen and v["metrics"]["render_started"] and v["metrics"]["alive_at_start"] and v["metrics"]["reaped"] and snap()==stable,"active cancel cleanup")
        lifecycle=a.Lifecycle();stage_seen=[]
        def cancel_stage():
            stage_seen.extend(p.name for p in store.iterdir() if p.name.startswith(".stage-"))
            require(stage_seen and lifecycle.cancel(),"actual staged cancel")
        v=record("precommit_cancel",timing.execute("b",t2["request"],lifecycle=lifecycle,before_commit=cancel_stage),"ROLLED_BACK")
        require(stage_seen and snap()==stable,"staged rollback")
        def fail_stage():raise OSError("injected precommit fault")
        v=record("precommit_fault",timing.execute("b",t2["request"],before_commit=fail_stage),"ROLLED_BACK")
        require(snap()==stable,"fault rollback")
        lifecycle=a.Lifecycle()
        v=record("recovery",timing.execute("b",t2["request"],lifecycle=lifecycle),"RENDERED")
        require(not lifecycle.cancel(),"commit wins late cancel")
        stable2=snap();require(len(list(store.iterdir()))==3,"bundle count")
        again=record("idempotent_retry",timing.execute("b",t2["request"]),"RENDERED")
        require(again["output_ref"]==v["output_ref"] and snap()==stable2,"duplicate mutation")
        # Real Store.put commits a fourth new bundle, then an injected readback
        # error is classified as FAILED/needs reconciliation, never ROLLED_BACK.
        get=timing.store.get
        def failed_readback(ref):raise OSError("injected committed readback failure")
        timing.store.get=failed_readback
        try:v=record("postcommit_readback_fault",timing.execute("c",t3["request"]),"FAILED")
        finally:timing.store.get=get
        require(v["reconciliation_required"] and len(list(store.iterdir()))==4,"commit retained")
        ref=v["possible_committed_ref"];rec,pcm=get(ref)
        require(rec["output_sha256"]==a.sha(pcm),"reconciled actual bundle")
        stable3=snap()
        v=record("postcommit_reconciliation_retry",timing.execute("c",t3["request"]),"RENDERED")
        require(v["output_ref"]==ref and snap()==stable3,"recovery no duplicate")
        for grant in (t1,p1,t2,t3,bad):
            for k in ("source_sha256","guide_sha256"):
                digest=grant["control"][k];require(a.sha(a.data_path(data,digest).read_bytes())==digest,"source unchanged")
        require(not any(p.name.startswith(".stage-") for p in store.iterdir()),"stage cleanup")
        observed=dict(bundles=len(list(store.iterdir())),source_files=len(list(data.iterdir())),
                      observed_final_workspace_bytes=sum(p.stat().st_size for p in tmp.rglob("*") if p.is_file()),
                      source_hashes_unchanged=True,store_snapshot_after_recovery=stable3)
    require(not tmp.exists(),"workspace removed")
    report=dict(format="audio-kg-r45-485-evidence/1",result="PASS",scope="bounded generated PCM E2/E3",
        actual_environment=dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform(),cpu_threads=1,gpu_bytes=0),
        claim=a.CLAIM,baseline="c4ebcbea9d58fbe1146769cebd7eaf7c95b5e398",source_pins=a.PINS,
        actual_cases=results,case_count=len(results),observed=observed,temporary_run_removed=True,
        wall_seconds=time.monotonic()-started,quality_status="NOT_ASSESSED",
        not_proven=["arbitrary geometry, production or natural song rights","historical NumPy2.5.5 runtime or cross-runtime ABI","real MIDI parser/alignment accuracy, automatic expression extraction, identity/natural quality","full general E01 service/worker replacement or R44 admission"])
    print(json.dumps(report,sort_keys=True,allow_nan=False))
if __name__=="__main__":run()
