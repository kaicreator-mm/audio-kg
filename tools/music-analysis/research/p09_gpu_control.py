"""P09 scoped no-ASR native GPU stage using admitted source-local prepare bytes.
Reuses existing stage-major supervised Demucs child and P09A /2 ledger.
One actual real source, no new source acquisition or provider use.
"""
import json,os,pathlib,sys,time,math,shutil
import sap_v2_contract as c
import pipeline_v2_intent as intent
import pipeline_v2_trial as trial
import pipeline_v2_trial_budget as b
import pipeline_v2_stem_assets as stems
import retained_separation as retained
import unified
from music_algorithms.alignment import correlate_channels
import numpy as np
import soundfile as sf
import stage_major as sm
import stage_major_boundary as boundary
import stage_major_supervisor as supervisor
import stage_major_host as host
P=pathlib.Path
sha=b.sha
CONFIG="9d0e17a9274b52b94c039d7d639add829ccff881e2e7df0ef3841b17d6f10808"
SOURCE="8db8c65d6ab0da941ee0072e2a9d0599c3a1bb88464cc239d207475e0cc129e7"
PREP={"request":"616fef6e10af7deb391626677f0233243abf65281b9b1ac9dd242d2e6237aa9d","child-result":"95d1caacecd94c72e4c6c2672a482e8b5e80deee2976af02b1be72ece6241604"}
CLOCK=dict(sample_rate_hz=44100,frame_count=8006796,source_channels=2)

def run(w,head,root):
    cfgpath=w/"config-7f8ca05.json";c.need(c.file_sha(cfgpath)==CONFIG,"P09 GPU runtime config")
    cfg=sm.read_json(cfgpath);script=P(cfg["git"]["worktree"])/"tools/music-analysis/research"
    c.need(P(sm.__file__).resolve()==script/"stage_major.py" and P(supervisor.__file__).resolve()==script/"stage_major_supervisor.py","P09 reused actual stage-major runtime")
    for name,h in cfg["scripts"].items():c.need(c.file_sha(script/name)==h,"P09 runtime script pin")
    old=w/"t05-execution-7408431366";d=w/"t05-redispatch-7413398464"
    c.need(c.file_sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895","P09 original admission")
    mf=w/"t05-live-candidate-7f8ca05.private.json";c.need(c.file_sha(mf)=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5","P09 manifest")
    comment=sm.read_json(old/"authenticated-comment.json")
    c.need(comment["id"]==7408431366 and comment["login"]=="kaicreator-mm" and sha(comment["body"].encode())=="67e7b59cd11f3bca2789cf276ef67095a30f1e19f777f672b96df04c01a244a0","P09 source owner")
    c.need((d/"authority.txt").read_text().startswith("owner redispatch #236/7413398464"),"P09 local scope")
    files=sm.read_json(old/"sources/manifest.json")["files"];f=next(x for x in files if x["sha256"]==SOURCE)
    c.need(f["id"]=="admitted-01" and SOURCE in {v["sha256"] for v in sm.read_json(mf)["sources"]},"P09 admitted source")
    src=retained._file(old/"sources",f["file"]);source=intent.source_identity(src,SOURCE,f["id"],{})
    p=d/"arm"/"phase-prepare"
    for k,h in PREP.items():c.need(c.file_sha(p/(k+".json"))==h,"P09 original prepare pin")
    rq,rr=[sm.read_json(p/(k+".json")) for k in ("request","child-result")]
    c.need(rq["inputs"][f["id"]]["source"]["sha256"]==SOURCE and rr["request_sha256"]==PREP["request"],"P09 original prepare linkage")
    a=rr["outputs"][f["id"]]["separation_input"];inp=retained._file(d/"arm",a["path"])
    c.need(retained._wave(d/"arm",a)==CLOCK["frame_count"] and a["sha256"]=="2e411e7069b2f3714f514dacdab923920bdbf18e22ae13cfe5443d5a55f841cb","P09 exact prepared PCM")
    c.need(root.parent.resolve()==w.resolve() and not root.exists(),"P09 fresh retained attempt root")
    root.mkdir(mode=0o700);objects=root/"objects";objects.mkdir(mode=0o700);work=root/"phase-demucs";work.mkdir(mode=0o700)
    def put(raw):
        h=sha(raw);q=objects/h
        if q.exists():c.need(q.read_bytes()==raw,"P09 evidence drift")
        else:
            with q.open("xb") as z:z.write(raw);z.flush();os.fsync(z.fileno())
        return h
    def read(h):
        q=objects/h
        return q.read_bytes() if q.is_file() else None
    # Copy only source-local retained prepared PCM, not original source or old stems.
    prepared=root/"admitted-01.wav";shutil.copyfile(inp,prepared);prepared.chmod(0o400)
    inputs={f["id"]:{"separation_input":sm.artifact(prepared,"separation_input",root,360,192*1024**2)}}
    c.need(inputs[f["id"]]["separation_input"]["sha256"]==a["sha256"],"P09 input copy")
    authraw=c.canonical(dict(format="audio-kg-p09-local-gpu-admission/1",source=source,scope="ONE_REAL_SOURCE_LOCAL_LIMITED_NO_ASR",claim_comment=7464465721,original_admission_sha256=c.file_sha(old/"admission.json"),acceptedClaims=0))
    auth=put(authraw)
    recipe=put(c.canonical(dict(format="audio-kg-p09-demucs-recipe/1",source=source,clock=CLOCK,prepare=PREP,input_sha256=a["sha256"],config_sha256=CONFIG,model=cfg["gpu"]["demucs_whisper"]["models"]["models/955717e8-8726e21a.th"],producer_head=head,controller_sha256=c.file_sha(P(__file__)),selected_asr="NOT_SELECTED",acceptedClaims=0)))
    limits=cfg["limits"]["demucs"];cost=dict(wall_seconds=630,host_bytes=limits["memory_max"],gpu_bytes=16*1024**3,output_bytes=256*1024**2,provider_calls=0)
    card=put(c.canonical(dict(format="audio-kg-trial-card/1",task=trial.TASKS["demucs"],stage="demucs",recipe_sha256=recipe,source_sha256=SOURCE,budget=cost,metrics=["supervised cgroup and sampled GPU cost","native geometry and reconstruction diagnostics"],decision_rule="LIMITED source-local candidates only")))
    child=trial.freeze(src,source,"demucs",recipe,card,auth,cost,read_blob=read,admit=lambda x:json.loads(x)["authority_sha256"]==auth,duration="long-360")
    ch=put(child);arm=c.canonical(dict(format=b.P09_FORMAT,kind="QUALIFICATION_ARM",source=source,arm_ref="P09-real-demucs-limited-v1",authority_sha256=auth,children=[ch],budget=cost));anchor=put(arm)
    identity=sha(c.canonical(dict(arm_sha256=anchor,child_sha256=ch,recipe_sha256=recipe,inputs=inputs,source=source)))
    db=unified.open_db(root/"unified.sqlite");b.initialize(db)
    args=dict(read_blob=read,admit_arm=lambda x:x==arm)
    b.open_arm(db,arm,anchor,src,**args)
    locks=host.Locks(cfg["locks"]);start=time.monotonic()
    try:
        with locks:
            pre,samples=host.settled([root],need=host.IDLE_NEEDED)
            c.need(not host.conflicts(pre),"P09 GPU preflight "+str(host.conflicts(pre)))
            res,new=b.reserve(db,arm,anchor,src,child,ch,identity,None,**args,admit_child=lambda x:x==child,admit_attempt=lambda x:json.loads(x)["identity_sha256"]==identity)
            c.need(new,"P09 no automatic redispatch")
            runtime=sm.digest({"config":CONFIG,"phase":"demucs"})
            req=boundary.request(root,work,"demucs",inputs,recipe,runtime,limits,cfg["scripts"]["stage_major_child.py"],"stage-major",CONFIG,cfg["duration"],False)
            gpu=P(cfg["gpu"]["demucs_whisper"]["python"]);cpu=P(cfg["cpu"]["python"])
            cmd=[gpu,"-B",script/"stage_major_child.py","--request",req,"--request-sha",sm.sha(req),"--config",cfgpath,"--config-sha",CONFIG,"--root",root,"--work",work,"--arm","stage-major"]
            env=dict(CUDA_VISIBLE_DEVICES="0",PYTHONDONTWRITEBYTECODE="1",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMBA_NUM_THREADS="1",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
            observed=supervisor.supervise(req,work,cpu,cmd,env,gpu=True,tree=work)
            accepted=boundary.accept(root,work,req,observed)
            telemetry=supervisor.telemetry(work);timing=sm.read_json(work/"child-timing.json")["phase_timing"]
            post,post_samples=host.settled([root],need=host.IDLE_NEEDED)
            c.need(not host.conflicts(post),"P09 GPU postflight "+str(host.conflicts(post)))
        out=sm.read_json(work/"child-result.json")["outputs"][f["id"]]
        coord=timing["coordinate_observation"]["tracks"][f["id"]]
        c.need(coord["normalized_pcm_exact"] and coord["input_frames"]==coord["loaded_frames"]==CLOCK["frame_count"] and timing["model_load_count"]==1 and len(timing["apply_ns"])==1,"P09 actual resident loader")
        c.need(all(retained._wave(root,x)==CLOCK["frame_count"] for x in out.values()),"P09 four stem geometry")
        checks=[]
        for lo in (0,CLOCK["frame_count"]//2-44100,CLOCK["frame_count"]-88200):
            hi=lo+88200
            def region(q):
                with sf.SoundFile(str(q)) as f:f.seek(lo);return f.read(hi-lo,dtype="float32",always_2d=True)
            x=region(prepared);y=sum((region(root/v["path"]) for v in out.values()),np.zeros_like(x))
            checks.extend(correlate_channels(x,y,441,lo))
        c.need(checks and all(x["peak_lag_frames"]==0 for x in checks),"P09 sampled alignment")
        receipt=dict(format="audio-kg-v2-separation-adaptation/1",source_sha256=SOURCE,clock=CLOCK,binding_sha256=recipe,stem_assets=out,
            alignment="NATIVE_GEOMETRY_AND_ORIGINAL_LOADER_ONLY",demucs_receipts={k:sm.sha(work/(k+".json")) for k in ("request","child-result","child-timing","manager-end")},
            prepare_receipts=PREP,acceptedClaims=0)
        raw=c.canonical(receipt);h=put(raw)
        asset=stems.make(raw,h,root,authorize=lambda a,z:a==h and z==receipt);ah=put(asset)
        handoff=stems.sap_handoff(asset,ah,root,authorize=lambda a,z:a==ah and c.canonical(z)==asset);hh=put(handoff)
        cost_actual=dict(wall_seconds=math.ceil((time.monotonic()-start)),host_bytes=telemetry["memory_peak"],gpu_bytes=telemetry["gpu_memory_peak_mib"]*1024**2,output_bytes=host.tree_bytes(work),provider_calls=0)
        ev=dict(format="audio-kg-p09-supervised-demucs-evidence/1",identity=identity,reservation_sha256=sha(res),receipt_sha256=h,stem_asset_sha256=ah,handoff_sha256=hh,
            supervisor_sha256=accepted["terminal"],telemetry=telemetry,observed=cost_actual,alignment=checks,selected_asr="NOT_SELECTED",acceptedClaims=0)
        eh=put(c.canonical(ev))
        terminal=b.finish(db,arm,anchor,src,identity,sha(res),"DONE",cost_actual,eh,**args,verify_terminal=lambda t:json.loads(t)["evidence_sha256"]==eh)
        c.need(json.loads(terminal)["state"]=="DONE","P09 GPU budget overrun")
        th=put(terminal);db.close();db=unified.open_db(root/"unified.sqlite")
        c.need(db.execute("SELECT state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(anchor,identity)).fetchone()==("DONE",terminal),"P09 retained terminal")
        # Read-only replay never calls the supervised child.
        again,fresh=b.reserve(db,arm,anchor,src,child,ch,identity,None,**args,admit_child=lambda x:x==child,admit_attempt=lambda x:json.loads(x)["identity_sha256"]==identity)
        c.need(again==res and not fresh,"P09 GPU no repeat dispatch")
        c.need(stems.sap_handoff(asset,ah,root,authorize=lambda a,z:a==ah and c.canonical(z)==asset)==handoff,"P09 stem handoff readback")
        result=dict(format="audio-kg-p09-real-demucs-result/1",source_sha256=SOURCE,clock=CLOCK,arm_sha256=anchor,terminal_sha256=th,recipe_sha256=recipe,config_sha256=CONFIG,prepared_sha256=a["sha256"],
            scope="ONE_REAL_SOURCE_LOCAL_LIMITED_NO_ASR",stem_count=4,stem_bytes=sum(x["bytes"] for x in out.values()),stem_sha256={k:v["sha256"] for k,v in out.items()},
            observed=cost_actual,reserved=cost,telemetry={k:v for k,v in telemetry.items() if k not in ("unit","manager_terminal")},model_load_count=timing["model_load_count"],apply_ns=timing["apply_ns"],
            native_call_ns=timing["native_call_ns"],cuda=timing["cuda"],alignment=checks,handoff_sha256=hh,asset_sha256=ah,receipt_sha256=h,
            gpu_pre_idle_samples=len(samples),gpu_post_idle_samples=len(post_samples),reopen_replay=True,asr_calls=0,provider_calls=0,acceptedClaims=0)
        receipt_pin=put(c.canonical(result));(root/"delivery-receipt.json").write_bytes(c.canonical(result))
        print("P09_GPU_ACTUAL",json.dumps(dict(result,delivery_receipt_sha256=receipt_pin),sort_keys=True),flush=True)
    finally:db.close()
if __name__=="__main__":
    os.umask(0o077);run(P(sys.argv[1]),sys.argv[2],P(sys.argv[3]))

def native_input_path(root,track_id):
    c.need(sm.track_ids_ok([track_id]),"P09 admitted single track ID")
    return P(root)/(track_id+".wav")

def execute_stage(w,root,db,arm,anchor,src,source,child,expected_head,prepared_payload,prepared_terminal,pcm_root,*,put,read,authorize,verify_prepare):
    """Actual supervised GPU attempt in the caller's already opened arm.
    Reservation identity includes the real predecessor terminal and payload.
    Never creates or replaces an arm, and never retries an uncertain attempt.
    """
    import p09_native_mix as native
    w,root,src=map(P,(w,root,src))
    cfgpath=w/"config-7f8ca05.json";c.need(c.file_sha(cfgpath)==CONFIG,"P09 GPU runtime config")
    cfg=sm.read_json(cfgpath);script=P(cfg["git"]["worktree"])/"tools/music-analysis/research"
    c.need(P(sm.__file__).resolve()==script/"stage_major.py" and P(supervisor.__file__).resolve()==script/"stage_major_supervisor.py","P09 reused actual stage-major runtime")
    for name,h0 in cfg["scripts"].items():c.need(c.file_sha(script/name)==h0,"P09 runtime script pin")
    SOURCE=source["content_sha256"];CLOCK=prepared_payload["prepared"]["clock"];f={"id":source["source_ref"]}
    c.need(CLOCK["sample_rate_hz"]==44100 and CLOCK["source_channels"]==2 and authorize(source) is True and verify_prepare(prepared_payload,prepared_terminal) is True,"P09 GPU predecessor authority")
    c.need(json.loads(prepared_terminal)["state"]=="DONE","P09 prepare terminal")
    ch=sha(child);z=json.loads(child);recipe=z["recipe_sha256"];cost=z["budget"]
    spec=json.loads(read(recipe))
    c.need(z["stage"]=="demucs" and z["source"]==source and spec["stage"]=="demucs" and spec["config_sha256"]==CONFIG and spec["source"]==source and spec["clock"]==CLOCK and spec["model"]==cfg["gpu"]["demucs_whisper"]["models"]["models/955717e8-8726e21a.th"] and spec["selected_asr"]=="NOT_SELECTED" and spec["input_mapping"]=="AUTHENTICATED_NATIVE_F32_ROUND_NEAREST_PCM16" and spec["controller_sha256"]==c.file_sha(P(__file__)),"P09 GPU recipe")
    limits=cfg["limits"]["demucs"];c.need(cost["host_bytes"]>=limits["memory_max"] and cost["gpu_bytes"]>0 and cost["provider_calls"]==0,"P09 GPU budget")
    prepare_receipts=dict(payload=put(c.canonical(prepared_payload)),terminal=put(prepared_terminal))
    args=dict(read_blob=read,admit_arm=lambda x:x==arm)
    identity=sha(c.canonical(dict(arm_sha256=anchor,child_sha256=ch,recipe_sha256=recipe,prepare_receipts=prepare_receipts,source=source)))
    work=root/"phase-demucs";prepared=native_input_path(root,f["id"])
    c.need(not work.exists() and not prepared.exists(),"P09 GPU fresh attempt paths")
    work.mkdir(mode=0o700)
    def prepare_input():
        _,x=native.restore(pcm_root,src,source,prepared_payload,CLOCK,authorize)
        # Explicit round-to-nearest PCM16 quantization of authenticated native float samples.
        pcm=np.clip(np.rint(x.astype(np.float64)*32768),-32768,32767).astype("<i2")
        sf.write(str(prepared),pcm,CLOCK["sample_rate_hz"],subtype="PCM_16")
        prepared.chmod(0o400)
        a=sm.artifact(prepared,"separation_input",root,360,192*1024**2)
        return prepared,{f["id"]:{"separation_input":a}}
    locks=host.Locks(cfg["locks"]);start=time.monotonic()
    with locks:
        pre,samples=host.settled([root],need=host.IDLE_NEEDED)
        c.need(not host.conflicts(pre),"P09 GPU preflight "+str(host.conflicts(pre)))
        from p09_stage_major_admission import require_ready
        require_ready(db,arm,anchor,src,child,expected_head,**args,admit_child=lambda x:x==child)
        res,new=b.reserve(db,arm,anchor,src,child,ch,identity,expected_head,**args,admit_child=lambda x:x==child,admit_attempt=lambda x:json.loads(x)["identity_sha256"]==identity)
        c.need(new,"P09 no automatic redispatch")
        # Materialize the exact native PCM as Demucs' PCM16 input under the reservation.
        prepared,inputs=prepare_input()
        c.need(inputs[f["id"]]["separation_input"]["pcm"]==dict(frames=CLOCK["frame_count"],rate=CLOCK["sample_rate_hz"],channels=CLOCK["source_channels"]),"P09 prepared GPU geometry")
        runtime=sm.digest({"config":CONFIG,"phase":"demucs"})
        req=boundary.request(root,work,"demucs",inputs,recipe,runtime,limits,cfg["scripts"]["stage_major_child.py"],"stage-major",CONFIG,cfg["duration"],False)
        gpu=P(cfg["gpu"]["demucs_whisper"]["python"]);cpu=P(cfg["cpu"]["python"])
        cmd=[gpu,"-B",script/"stage_major_child.py","--request",req,"--request-sha",sm.sha(req),"--config",cfgpath,"--config-sha",CONFIG,"--root",root,"--work",work,"--arm","stage-major"]
        env=dict(CUDA_VISIBLE_DEVICES="0",PYTHONDONTWRITEBYTECODE="1",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMBA_NUM_THREADS="1",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
        observed=supervisor.supervise(req,work,cpu,cmd,env,gpu=True,tree=work)
        accepted=boundary.accept(root,work,req,observed)
        telemetry=supervisor.telemetry(work);timing=sm.read_json(work/"child-timing.json")["phase_timing"]
        post,post_samples=host.settled([root],need=host.IDLE_NEEDED)
        c.need(not host.conflicts(post),"P09 GPU postflight "+str(host.conflicts(post)))
    out=sm.read_json(work/"child-result.json")["outputs"][f["id"]]
    coord=timing["coordinate_observation"]["tracks"][f["id"]]
    c.need(coord["normalized_pcm_exact"] and coord["input_frames"]==coord["loaded_frames"]==CLOCK["frame_count"] and timing["model_load_count"]==1 and len(timing["apply_ns"])==1,"P09 actual resident loader")
    c.need(all(retained._wave(root,x)==CLOCK["frame_count"] for x in out.values()),"P09 four stem geometry")
    checks=[]
    for lo in (0,CLOCK["frame_count"]//2-44100,CLOCK["frame_count"]-88200):
        hi=lo+88200
        def region(q):
            with sf.SoundFile(str(q)) as f:f.seek(lo);return f.read(hi-lo,dtype="float32",always_2d=True)
        x=region(prepared);y=sum((region(root/v["path"]) for v in out.values()),np.zeros_like(x))
        checks.extend(correlate_channels(x,y,441,lo))
    c.need(checks and all(x["peak_lag_frames"]==0 for x in checks),"P09 sampled alignment")
    receipt=dict(format="audio-kg-v2-separation-adaptation/1",source_sha256=SOURCE,clock=CLOCK,binding_sha256=recipe,stem_assets=out,
        alignment="NATIVE_GEOMETRY_AND_ORIGINAL_LOADER_ONLY",demucs_receipts={k:sm.sha(work/(k+".json")) for k in ("request","child-result","child-timing","manager-end")},
        prepare_receipts=prepare_receipts,acceptedClaims=0)
    raw=c.canonical(receipt);h=put(raw)
    asset=stems.make(raw,h,root,authorize=lambda a,z:a==h and z==receipt);ah=put(asset)
    handoff=stems.sap_handoff(asset,ah,root,authorize=lambda a,z:a==ah and c.canonical(z)==asset);hh=put(handoff)
    cost_actual=dict(wall_seconds=math.ceil((time.monotonic()-start)),host_bytes=telemetry["memory_peak"],gpu_bytes=telemetry["gpu_memory_peak_mib"]*1024**2,output_bytes=host.tree_bytes(work)+prepared.stat().st_size,provider_calls=0)
    ev=dict(format="audio-kg-p09-supervised-demucs-evidence/1",identity=identity,reservation_sha256=sha(res),receipt_sha256=h,stem_asset_sha256=ah,handoff_sha256=hh,
        supervisor_sha256=accepted["terminal"],telemetry=telemetry,observed=cost_actual,alignment=checks,selected_asr="NOT_SELECTED",acceptedClaims=0)
    eh=put(c.canonical(ev))
    terminal=b.finish(db,arm,anchor,src,identity,sha(res),"DONE",cost_actual,eh,**args,verify_terminal=lambda t:json.loads(t)["evidence_sha256"]==eh)
    c.need(json.loads(terminal)["state"]=="DONE","P09 GPU budget overrun")

    th=put(terminal)
    result=dict(format="audio-kg-p09-real-demucs-result/1",source_sha256=SOURCE,clock=CLOCK,arm_sha256=anchor,terminal_sha256=th,recipe_sha256=recipe,config_sha256=CONFIG,prepared_sha256=inputs[f["id"]]["separation_input"]["sha256"],
        scope="ONE_REAL_SOURCE_LOCAL_LIMITED_NO_ASR",stem_count=4,stem_bytes=sum(x["bytes"] for x in out.values()),stem_sha256={k:v["sha256"] for k,v in out.items()},
        observed=cost_actual,reserved=cost,telemetry={k:v for k,v in telemetry.items() if k not in ("unit","manager_terminal")},model_load_count=timing["model_load_count"],apply_ns=timing["apply_ns"],
        native_call_ns=timing["native_call_ns"],cuda=timing["cuda"],alignment=checks,handoff_sha256=hh,asset_sha256=ah,receipt_sha256=h,
        gpu_pre_idle_samples=len(samples),gpu_post_idle_samples=len(post_samples),reopen_replay=False,asr_calls=0,provider_calls=0,acceptedClaims=0)

    put(c.canonical(result))
    return result,terminal,identity,asset,handoff

