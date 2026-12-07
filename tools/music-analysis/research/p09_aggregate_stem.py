"""P09 four-stage aggregate glue, existing GPU lease and CPU invoke.
Native worker emits only bounded JSON; large stems never leave source host.
"""
import pathlib,json,os,sys
import sap
import sap_v2_contract as c
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_invoke as inv
import pipeline_v2_trial_failure as failure
from pipeline_v2_local_process import Limits,run_json
from knowledge_consumption import integrity
import p09_stem_features as sfstage
import pipeline_v2_stem_assets as stems
import unified
P=pathlib.Path;sha=b.sha
WORKER=P(__file__).resolve()

def worker(root,request):
    z=json.loads(request.read_bytes());read=lambda h:(root/"objects"/h).read_bytes()
    c.need(all(sha(read(h))==h for h in z["pins"].values()),"P09 worker object pins")
    p=z["pins"];g=read(p["gpu"]);gt=read(p["gpu_terminal"]);m=read(p["manifest"])
    result,recipe,assets=sfstage.analyze(root,g,p["gpu"],m,gt,read(p["legacy"]),read(p["candidate"]),read(p["schema"]),*z["interval"],
        authorize=lambda h,o,t,i:h==p["gpu"] and c.canonical(o)==g and c.canonical(t)==gt and i==z["interval"],read_evidence=read)
    dest=root/"stem-features";dest.mkdir(mode=0o700)
    for k,v in assets.items():
        q=dest/k;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(v)
    (dest/"recipe.json").write_bytes(recipe)
    print(json.dumps(result,separators=(",",":"),allow_nan=False),flush=True)

def execute(w,root,db,arm,anchor,path,source,children,prepared,pt,pcmroot,head,evdir,repo,*,put,read,authorize,verify_prepare):
    import p09_gpu_control as gpu
    g,gt,gid,manifest,handoff=gpu.execute_stage(w,root,db,arm,anchor,path,source,children[0],head,prepared,pt,pcmroot,put=put,read=read,authorize=authorize,verify_prepare=verify_prepare)
    c.need(g["arm_sha256"]==anchor and g["terminal_sha256"]==sha(gt),"P09 same arm GPU")
    m=json.loads(manifest)
    paths={"stem_"+k:sap.safe(root,v["locator"]) for k,v in m["assets"].items()}
    def gpu_ok(con,z,t):
        if z!=g or t!=gt or authorize(source) is not True:return False
        row=con.execute("SELECT state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(anchor,gid)).fetchone()
        ev=json.loads(read(json.loads(gt)["evidence_sha256"]))
        return row==("DONE",gt) and ev["stem_asset_sha256"]==sha(manifest) and ev["observed"]==g["observed"] and all(c.file_sha(v)==g["stem_sha256"][k.removeprefix("stem_")] for k,v in paths.items())
    c.need(gpu_ok(db,g,gt),"P09 actual GPU prerequisite")
    D=repo/"docs/architecture/v020/sap-v2";schema=(repo/"docs/architecture/v020/song-assets/records.schema.json").read_bytes()
    legacy=json.loads((D/"P05-FIRST-ADAPTATION-RESULT.json").read_bytes())["rows"][0]["binding"].encode()
    candidate=(D/"P05-CANDIDATE-SCOPED-BINDING.json").read_bytes()
    for h in {sfstage.NEGATIVE}|{e["receipt_sha256"] for raw in (legacy,candidate) for m0 in json.loads(raw)["modules"] for e in m0["evaluations"]}:
        c.need(put((evdir/h).read_bytes())==h,"P09 stem qualification object")
    pins=dict(gpu=put(c.canonical(g)),gpu_terminal=put(gt),manifest=put(manifest),legacy=put(legacy),candidate=put(candidate),schema=put(schema))
    clock=g["clock"];sc=dict(track="vocals",clock=clock,start_frame=0,end_frame=8*clock["sample_rate_hz"])
    child=children[1];ch=sha(child);z=json.loads(child);cost=z["budget"];recipe=json.loads(read(z["recipe_sha256"]))
    c.need(recipe["stage"]=="stem_cpu" and recipe["source"]==source and recipe["scope"]==sc and recipe["stem_worker_sha256"]==c.file_sha(P(sfstage.__file__)) and recipe["aggregate_worker_sha256"]==c.file_sha(WORKER) and recipe["legacy_binding"]==pins["legacy"] and recipe["candidate_binding"]==pins["candidate"],"P09 stem recipe scope")
    impl=put(WORKER.read_bytes());pr={k:pins[k] for k in ("gpu","gpu_terminal","manifest")};evidence=[pins[k] for k in ("legacy","candidate","schema")]
    args=dict(read_blob=read,admit_arm=lambda x:x==arm,admit_child=lambda x:x==child)
    inp=inv.inputs(arm,anchor,child,ch,path,sc,impl,evidence,pr,**args);identity=unified.identity(inv.NAME,inp)
    request=root/"stem-request.json";raw=c.canonical(dict(pins=pins,interval=[sc["start_frame"],sc["end_frame"]]))
    request.write_bytes(raw)
    observed=[]
    def validate(z):
        if not gpu_ok(db,g,gt):return False
        c.need(z["source_sha256"]==source["content_sha256"] and z["clock"]==clock and z["interval"]==[0,sc["end_frame"]] and z["gpu_delivery_sha256"]==pins["gpu"] and z["gpu_terminal_sha256"]==pins["gpu_terminal"] and z["manifest_sha256"]==pins["manifest"] and z["acceptedClaims"]==0,"P09 stem payload")
        dest=root/"stem-features";c.need(c.file_sha(dest/"recipe.json")==z["recipe_sha256"],"P09 stem result recipe")
        c.need(all(c.file_sha(sap.safe(dest,k))==v["sha256"] and sap.safe(dest,k).stat().st_size==v["bytes"] for k,v in z["artifacts"].items()),"P09 actual stem feature bytes")
        return True
    def run():
        c.need(not (root/"stem-features").exists() and request.read_bytes()==raw,"P09 fresh stem attempt")
        env=dict(os.environ,CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMBA_NUM_THREADS="1",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
        o=run_json([sys.executable,str(WORKER),str(root),str(request)],cwd=repo,env=env,limits=Limits(cost["wall_seconds"],cost["host_bytes"],1024**2,16*1024**2))
        dest=root/"stem-features";size=sum(p.stat().st_size for p in dest.rglob("*") if p.is_file()) if dest.exists() else 0
        o["retained_new_pcm_bytes"]=size;observed.append(o)
        if o["status"]!="DONE":raise failure.ProcessFailure(o)
        return o["payload"]
    def measure(z):
        o=observed[-1];return dict(wall_seconds=o["wall_seconds_ceiling"],host_bytes=o["wait4_peak_rss_bytes"],gpu_bytes=0,output_bytes=o["retained_new_pcm_bytes"]+len(c.canonical(z)),provider_calls=0)
    def verify_terminal(t):
        a=json.loads(t);v=read(a["evidence_sha256"]);return isinstance(v,bytes) and sha(v)==a["evidence_sha256"] and (a["requested_state"]!="DONE" or json.loads(v)["identity"]==identity)
    def call():
        return inv.invoke(db,arm,anchor,child,ch,path,sc,impl,evidence,pr,json.loads(gt)["reservation_sha256"],**args,
            admit_attempt=lambda r:json.loads(r)["identity_sha256"]==identity,verify_inputs=lambda r:r==c.canonical(inp) and gpu_ok(db,g,gt),
            run=run,validate=validate,measure=measure,publish_evidence=put,verify_terminal=verify_terminal,durable_checkpoint=True)
    from p09_stage_major_admission import require_ready
    require_ready(db,arm,anchor,path,child,json.loads(gt)["reservation_sha256"],**args)
    f,ft,ran=call();c.need(ran and len(observed)==1,"P09 actual stem CPU worker")
    c.need(call()==(f,ft,False) and len(observed)==1,"P09 exact stem cache")
    assets={k:sap.safe(root/"stem-features",k).read_bytes() for k in f["artifacts"]}
    def verify(con,stage,z,t):
        if stage=="demucs":return gpu_ok(con,z,t)
        if stage!="stem_cpu" or z!=f or t!=ft or not gpu_ok(con,g,gt):return False
        p,actual=integrity.read(con,source["content_sha256"],inv.NAME,identity,unified.identity)
        integrity.check_history(con,source["content_sha256"],inv.NAME,identity,p,unified.identity)
        row=con.execute("SELECT state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(anchor,identity)).fetchone()
        return row==("DONE",ft) and actual==inp and p==f and json.loads(read(json.loads(ft)["evidence_sha256"]))["payload_sha256"]==integrity.digest(f) and all(c.file_sha(sap.safe(root/"stem-features",k))==sha(v) for k,v in assets.items())
    put(c.canonical(f));put(ft)
    stats=dict(gpu=g,stem_cpu=f,stage_identities=[gid,identity],stem_worker_seconds=observed[0]["wall_seconds"],stem_worker_cache_hits=1,acceptedClaims=0)
    return dict(gpu=g,gpu_terminal=gt,feature=f,feature_terminal=ft,manifest=manifest,assets=assets,stem_files=paths),verify,stats

if __name__=="__main__":worker(P(sys.argv[1]),P(sys.argv[2]))
