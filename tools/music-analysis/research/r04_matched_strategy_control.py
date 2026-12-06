"""Actual retained Drive source, shared CQT strategy comparison via P09A.

Local CPU only. Use the existing two-song Owner admission and prospective
#262 scope. No source/audio/feature upload, external model or production grant.
"""
import hashlib,json,os,pathlib,sys,tempfile
import unified
import sap_v2_contract as c
import pipeline_v2_intent as p
import pipeline_v2_trial as t
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_invoke as v
import pipeline_v2_trial_failure as failure
from song_assets.pipeline_v2_local_process import Limits,run_json
import pipeline_v2_mix_features as mix
import scoped_module_binding as binder
import r04_matched_strategy as m
P=pathlib.Path
ROOT=P(__file__).resolve().parents[3]
D=ROOT/"docs/architecture/v020/sap-v2"
WORKER=P(__file__).resolve()

def sha(raw):return hashlib.sha256(raw).hexdigest()
def file_sha(path):return c.file_sha(path)
def worker(path,source_raw):
    source=json.loads(source_raw)
    z=m.analyze(path,source,authorize=lambda s:s==source)
    c.need(m.validate(z,source["content_sha256"]),"R04 worker output")
    print(json.dumps(z,allow_nan=False,separators=(",",":")),flush=True)

def run(w,evdir,root):
    old=w/"t05-execution-7408431366";d=w/"t05-redispatch-7413398464"
    assert file_sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895"
    assert file_sha(w/"t05-live-candidate-7f8ca05.private.json")=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5"
    original=json.loads((old/"authenticated-comment.json").read_bytes())
    assert original["id"]==7408431366 and original["login"]=="kaicreator-mm" and sha(original["body"].encode())=="67e7b59cd11f3bca2789cf276ef67095a30f1e19f777f672b96df04c01a244a0"
    assert "decision=ACCEPT_SCOPED_TWO_REAL_SONG_EXECUTION_ADMISSION" in original["body"]
    assert (d/"authority.txt").read_text().startswith("owner redispatch #236/7413398464")
    allowed={s["sha256"] for s in json.loads((w/"t05-live-candidate-7f8ca05.private.json").read_bytes())["sources"]}
    files=json.loads((old/"sources/manifest.json").read_bytes())["files"]
    assert len(files)==len(allowed)==2 and {f["sha256"] for f in files}==allowed
    store=root/"objects";store.mkdir()
    def put(raw):
        h=sha(raw);f=store/h
        if f.exists():assert f.read_bytes()==raw
        else:
            with f.open("xb") as out:out.write(raw);out.flush();os.fsync(out.fileno())
        return h
    def read(h):
        f=store/h
        return f.read_bytes() if f.is_file() else None
    loc=json.loads((D/"R04-EVIDENCE-LOCATORS.json").read_bytes())
    for h in loc["locators"]:
        raw=(evdir/h).read_bytes();assert put(raw)==h
    fragments=[]
    for n in ("R02AI-MODULE-REGISTRY.json","R02AI-MODULE-REGISTRY-V2.json","P04-MODULE-REGISTRY.json","P04-MODULE-REGISTRY-V3.json"):
        raw=(D/n).read_bytes();fragments.append((raw,put(raw)))
    binding=binder.bind(fragments,list(mix.REQUIRED.items()),read_asset=lambda path:(ROOT/path).read_bytes(),
        read_evidence=read,authorize=lambda raw:json.loads(raw)["scope"]=="ADAPTATION_EVALUATION_ONLY")
    bh=put(binding)
    mods=json.loads(binding)["modules"]
    impl=put((ROOT/"tools/music-analysis/research/r04_matched_strategy.py").read_bytes())
    worker_pin=put(WORKER.read_bytes())
    deps={path:put((ROOT/path).read_bytes()) for path in (
        "pipelines/music-analysis/song_assets/pipeline_v2_prepare.py",
        "pipelines/music-analysis/song_assets/pipeline_v2_pcm.py",
        "pipelines/music-analysis/music_algorithms/resampling.py",
        "pipelines/music-analysis/song_assets/pipeline_v2_local_process.py",
        "pipelines/music-analysis/song_assets/pipeline_v2_trial_invoke.py")}
    ev_pins=sorted(set(e["receipt_sha256"] for mod in mods for e in mod["evaluations"]))
    evidence=[bh,worker_pin,*sorted(deps.values()),*ev_pins]
    assert len(evidence)==len(set(evidence)) and len(evidence)<=16
    db=unified.open_db(root/"unified.sqlite");b.initialize(db)
    try:
        for i,f in enumerate(files,1):
            path=old/"sources"/f["file"];assert path.resolve().parent==(old/"sources").resolve()
            source=p.source_identity(path,f["sha256"],f["id"],{})
            # Prior source-clock receipt is independently scoped; actual worker re-decodes and returns exact clock.
            expected_clocks=[8006796,8076651]
            clock=dict(sample_rate_hz=44100,frame_count=expected_clocks[i-1],source_channels=2)
            scope=dict(track="mix",clock=clock,start_frame=0,end_frame=20*44100)
            budget=dict(wall_seconds=100,host_bytes=2*1024**3,gpu_bytes=0,output_bytes=65536,provider_calls=0)
            authority=put(c.canonical(dict(format="audio-kg-r04-scoped-local-authority/1",issue="#262",claim_comment=7459402397,
                prior_admission_sha256=file_sha(old/"admission.json"),source_sha256=f["sha256"],scope=scope,
                usage="LOCAL_ANALYSIS_ONLY",provider_calls=0,acceptedClaims=0)))
            rec=c.canonical(dict(format="audio-kg-r04-matched-strategy-recipe/1",source_sha256=f["sha256"],scope=scope,
                implementation_sha256=impl,worker_sha256=worker_pin,binding_sha256=bh,dependencies=deps,
                baseline="FIXED_CQT_CANDIDATE",enhancement="BEAT_SYNC_CQT_ONLY_IF_CONSISTENT_PULSE",
                shared_features=True,quality_reference="UNAVAILABLE",acceptedClaims=0))
            rh=put(rec)
            card=put(c.canonical(dict(format="audio-kg-trial-card/1",task="R02A",stage="mix_cpu",
                recipe_sha256=rh,source_sha256=f["sha256"],budget=budget,
                metrics=["time-weighted candidate coverage","shared feature count","observed direct child time and RSS","route and stop"],
                decision_rule="retain fixed route unless existing rhythm.choose returns consistent pulse; no truth or superiority claim")))
            child=t.freeze(path,source,"mix_cpu",rh,card,authority,budget,read_blob=read,
                admit=lambda x:json.loads(x)["authority_sha256"]==authority,duration="long-360")
            ch=sha(child);arm=c.canonical(dict(format=b.FORMAT,kind="QUALIFICATION_ARM",source=source,
                arm_ref="R04-matched-shared-features-v1",authority_sha256=authority,children=[ch],budget=budget))
            anchor=sha(arm);obs=[];terms=set()
            b.open_arm(db,arm,anchor,path,read_blob=read,admit_arm=lambda x:x==arm)
            env=dict(PYTHONPATH=os.environ["PYTHONPATH"],CUDA_VISIBLE_DEVICES="",OPENBLAS_NUM_THREADS="1",
                OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMBA_NUM_THREADS="1",PATH="/usr/bin:/bin",LANG="C.UTF-8",
                PYTHONDONTWRITEBYTECODE="1",NUMBA_CACHE_DIR=str(root/"numba"))
            def run_worker():
                o=run_json([sys.executable,str(WORKER),"worker",str(path),c.canonical(source).decode()],
                    cwd=ROOT,env=env,limits=Limits(100,4*1024**3,65536,64*1024**2))
                obs.append(o)
                if o["status"]!="DONE":raise failure.ProcessFailure(o)
                return o["payload"]
            def measure(payload):
                o=obs[-1];return dict(wall_seconds=o["wall_seconds_ceiling"],host_bytes=o["wait4_peak_rss_bytes"],
                    gpu_bytes=0,output_bytes=len(c.canonical(payload)),provider_calls=0)
            def valid(z):
                return m.validate(z,f["sha256"]) and z["clock"]==clock and z["interval"]==[0,scope["end_frame"]]
            def call(verify_terminal):
                return v.invoke(db,arm,anchor,child,ch,path,scope,impl,evidence,{},None,
                    read_blob=read,admit_arm=lambda x:x==arm,admit_child=lambda x:x==child,
                    admit_attempt=lambda x:json.loads(x)["child_sha256"]==ch,
                    verify_inputs=lambda x:json.loads(x)["source"]==source and json.loads(x)["scope"]==scope
                        and json.loads(x)["recipe_sha256"]==rh,
                    run=run_worker,validate=valid,measure=measure,publish_evidence=put,verify_terminal=verify_terminal)
            try:
                payload,terminal,ran=call(lambda x:terms.add(x) is None)
            except Exception:
                # Preserve actual measured failure and its terminal status, without exposing private payload.
                row=db.execute("SELECT state,terminal FROM sap_v2_trial_reservation WHERE arm=?",(anchor,)).fetchone()
                print("R04_SOURCE_FAILED",i,row[0] if row else "NOT_RESERVED",
                      json.loads(row[1])["observed"] if row and row[1] else None,
                      obs[-1]["status"] if obs else "NO_PROCESS",flush=True)
                raise
            assert ran and len(obs)==1 and valid(payload)
            assert call(lambda x:x==terminal)==(payload,terminal,False) and len(obs)==1
            term=json.loads(terminal);assert term["state"]=="DONE"
            assert sha(read(term["evidence_sha256"]))==term["evidence_sha256"]
            z=dict(alias=i,clock=clock,interval=payload["interval"],status=payload["status"],
                comparison=payload.get("comparison"),projection=payload["projection"],feature_shape=payload.get("feature_shape"),
                feature_sha256=payload.get("feature_sha256"),shared_feature_calls=payload.get("shared_feature_calls",0),
                prep_seconds=payload["prep_seconds"],feature_seconds=payload.get("feature_seconds"),
                recipe_sha256=rh,binding_sha256=bh,arm_sha256=anchor,terminal_sha256=sha(terminal),
                observed=term["observed"],actual_wall_seconds=obs[0]["wall_seconds"],reused=True,
                actual_process_calls=1,acceptedClaims=0)
            print("R04_MATCHED_SOURCE",json.dumps(z,sort_keys=True,allow_nan=False),flush=True)
        assert db.execute("SELECT count(*) FROM sap_v2_trial_reservation WHERE state='DONE'").fetchone()[0]==2
        assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        print("R04_MATCHED_TWO_SOURCES_PASS",flush=True)
    finally:db.close()

if __name__=="__main__":
    if sys.argv[1]=="worker":worker(P(sys.argv[2]),sys.argv[3])
    else:
        with tempfile.TemporaryDirectory(prefix="audio-r04-matched-") as temp:
            run(P(sys.argv[1]),P(sys.argv[2]),P(temp))
