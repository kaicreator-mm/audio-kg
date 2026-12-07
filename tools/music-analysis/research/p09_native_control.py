"""One actual admitted real song native CPU stages and sealed SAP.

This controller uses the existing source-local Owner admission and the P09
bounded implementation claim. No provider, ASR, separation or production
authorization. Private results stay on the original source host.
"""
import pathlib,json,sys,tempfile,os,time
import unified,sap
import sap_v2_contract as c
import pipeline_v2_intent as intent
import pipeline_v2_trial as trial
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_invoke as invoke
import pipeline_v2_mix_features as mix
import scoped_module_binding as binder
import p09_native_mix as native
import p09_native_delivery as delivery
from knowledge_consumption import integrity
P=pathlib.Path;ROOT=P(__file__).resolve().parents[3];D=ROOT/"docs/architecture/v020/sap-v2";sha=b.sha

def run(w,head,evdir,root,with_stems=False,aggregate=False):
    old=w/"t05-execution-7408431366";d=w/"t05-redispatch-7413398464"
    c.need(c.file_sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895","P09 original admission")
    mf=w/"t05-live-candidate-7f8ca05.private.json"
    c.need(c.file_sha(mf)=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5","P09 admitted manifest")
    comment=sap.read_json(old/"authenticated-comment.json")
    c.need(comment["id"]==7408431366 and comment["login"]=="kaicreator-mm" and sha(comment["body"].encode())=="67e7b59cd11f3bca2789cf276ef67095a30f1e19f777f672b96df04c01a244a0" and "decision=ACCEPT_SCOPED_TWO_REAL_SONG_EXECUTION_ADMISSION" in comment["body"],"P09 owner admission")
    c.need((d/"authority.txt").read_text().startswith("owner redispatch #236/7413398464"),"P09 retained scope")
    allowed={x["sha256"] for x in sap.read_json(mf)["sources"]}
    files=sap.read_json(old/"sources/manifest.json")["files"]
    c.need(len(files)==len(allowed)==2 and {x["sha256"] for x in files}==allowed,"P09 exact source set")
    f=files[0];path=sap.safe(old/"sources",f["file"]);source=intent.source_identity(path,f["sha256"],f["id"],{})
    clock=dict(sample_rate_hz=44100,frame_count=8006796,source_channels=2)
    auth=lambda s:s==source and c.file_sha(path)==source["content_sha256"]
    store=root/"objects";store.mkdir();pcmroot=root/"pcm";pcmroot.mkdir()
    def put(raw):
        h=sha(raw);f=store/h
        if f.exists():c.need(f.read_bytes()==raw,"P09 object drift")
        else:
            with f.open("xb") as out:out.write(raw);out.flush();os.fsync(out.fileno())
        return h
    def read(h):
        f=store/h
        return f.read_bytes() if f.is_file() else None
    loc=sap.read_json(D/"R04-EVIDENCE-LOCATORS.json")["locators"]
    for h in loc:c.need(put((evdir/h).read_bytes())==h,"P09 exact adaptation evidence")
    fragments=[]
    for name in ("R02AI-MODULE-REGISTRY.json","R02AI-MODULE-REGISTRY-V2.json","P04-MODULE-REGISTRY.json","P04-MODULE-REGISTRY-V3.json"):
        raw=(D/name).read_bytes();fragments.append((raw,put(raw)))
    binding=binder.bind(fragments,list(mix.REQUIRED.items()),read_asset=lambda p:(ROOT/p).read_bytes(),read_evidence=read,
        authorize=lambda raw:json.loads(raw)["scope"]=="ADAPTATION_EVALUATION_ONLY")
    bh=put(binding);ixraw=(D/"R04-UNIFIED-TECHNICAL-INDEX.json").read_bytes();ix=put(ixraw)
    record=json.loads(ixraw)["records"]["COMBO-R04-MATCHED@1"]
    c.need(record["state"]=="LIMITED" and record["scope"]=="RETAINED_LOCAL","P09 limited route")
    rh="0ebf0f04afbdecf02c4ba1aea171efca7ca756d1f5311904bb0a5462f0cf32bd"
    c.need(put((evdir/rh).read_bytes())==rh,"P09 matched actual evidence")
    impl=put(native.WORKER.read_bytes())
    assets={p:c.file_sha(ROOT/p) for p in (
        "pipelines/music-analysis/song_assets/p09_native_mix.py","pipelines/music-analysis/song_assets/p09_native_delivery.py",
        "pipelines/music-analysis/song_assets/pipeline_v2_prepare.py","pipelines/music-analysis/song_assets/pipeline_v2_pcm.py",
        "pipelines/music-analysis/song_assets/pipeline_v2_mix_features.py","pipelines/music-analysis/song_assets/source_clock.py",
        "tools/music-analysis/research/p09_native_control.py")}
    scope=[dict(track="mix",clock=clock,start_frame=0,end_frame=end) for end in (clock["frame_count"],20*44100)]
    costs=[dict(wall_seconds=100,host_bytes=4*1024**3,gpu_bytes=0,output_bytes=70*1024**2,provider_calls=0),
           dict(wall_seconds=120,host_bytes=4*1024**3,gpu_bytes=0,output_bytes=40*1024**2,provider_calls=0)]
    prior_failure=None
    if aggregate:
        from p09_reconcile_first_gpu_failure import ARM,RES
        prev=sap.ro(w/"p09-aggregate-255-6eb1ee80"/"unified.sqlite")
        try:state,terminal=prev.execute("SELECT state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND receipt=?",(ARM,RES)).fetchone()
        finally:prev.close()
        c.need(state=="FAILED" and json.loads(terminal)["state"]=="FAILED","P09 prior failed control reconciled before new corrected control")
        prior_failure=dict(arm_sha256=ARM,reservation_sha256=RES,terminal_sha256=put(terminal))
    authority=put(c.canonical(dict(format="audio-kg-p09-local-scope/1",source=source,claim_comment=7464465721,original_admission=c.file_sha(old/"admission.json"),
        scope="LOCAL_LIMITED_NATIVE_CANDIDATE_ONLY",provider_calls=0,acceptedClaims=0,**({"prior_control_failure":prior_failure} if aggregate else {}))))
    children=[];recipes=[]
    for stage,sc,cost in zip(("prepare","mix_cpu"),scope,costs):
        recipe=put(c.canonical(dict(format="audio-kg-p09-native-recipe/1",stage=stage,source=source,scope=sc,implementation_sha256=impl,assets=assets,
            binding_sha256=bh,r04_index_sha256=ix,r04_matched_receipt_sha256=rh,route="FIXED_CQT_CANDIDATE" if stage=="mix_cpu" else "NATIVE_DECODE",acceptedClaims=0)))
        recipes.append(recipe)
        card=put(c.canonical(dict(format="audio-kg-trial-card/1",task=trial.TASKS[stage],stage=stage,recipe_sha256=recipe,
            source_sha256=source["content_sha256"],budget=cost,metrics=["native clock","bounded observed process costs","actual output bytes","no independent music accuracy"],decision_rule="limited local source candidate only")))
        children.append(trial.freeze(path,source,stage,recipe,card,authority,cost,read_blob=read,admit=lambda x:json.loads(x)["authority_sha256"]==authority,duration="long-360"))
    if aggregate:
        import p09_gpu_control as gpu
        import p09_stem_features as sfstage
        import p09_aggregate_stem as combined
        config=w/"config-7f8ca05.json";c.need(c.file_sha(config)==gpu.CONFIG,"P09 runtime pin")
        cfg=sap.read_json(config)
        for stage,sc,cost in (
            ("demucs",scope[0],dict(wall_seconds=630,host_bytes=cfg["limits"]["demucs"]["memory_max"],gpu_bytes=16*1024**3,output_bytes=300*1024**2,provider_calls=0)),
            ("stem_cpu",dict(scope[0],track="vocals",end_frame=8*44100),dict(wall_seconds=120,host_bytes=4*1024**3,gpu_bytes=0,output_bytes=16*1024**2,provider_calls=0))):
            recipe=put(c.canonical(dict(format="audio-kg-p09-aggregate-recipe/1",stage=stage,source=source,clock=clock,scope=sc,config_sha256=gpu.CONFIG,
                model=cfg["gpu"]["demucs_whisper"]["models"]["models/955717e8-8726e21a.th"],selected_asr="NOT_SELECTED",
                controller_sha256=c.file_sha(P(gpu.__file__)),stem_worker_sha256=c.file_sha(P(sfstage.__file__)),aggregate_worker_sha256=c.file_sha(P(combined.__file__)),legacy_binding=sfstage.LEGACY,candidate_binding=sfstage.CANDIDATE,
                input_mapping="AUTHENTICATED_NATIVE_F32_ROUND_NEAREST_PCM16",acceptedClaims=0)))
            card=put(c.canonical(dict(format="audio-kg-trial-card/1",task=trial.TASKS[stage],stage=stage,recipe_sha256=recipe,source_sha256=source["content_sha256"],budget=cost,
                metrics=["actual supervised resources","exact stage dependency"],decision_rule="limited local source candidate only")))
            children.append(trial.freeze(path,source,stage,recipe,card,authority,cost,read_blob=read,admit=lambda x:json.loads(x)["authority_sha256"]==authority,duration="long-360"))
            recipes.append(recipe);costs.append(cost);scope.append(sc)
        for p in (gpu.__file__,sfstage.__file__,combined.__file__):
            q=P(p);assets[str(q.relative_to(ROOT))]=c.file_sha(q)
    hashes=[put(x) for x in children]
    arm=c.canonical(dict(format=b.AGGREGATE_FORMAT if aggregate else b.P09_FORMAT,kind="QUALIFICATION_ARM",source=source,arm_ref="P09-one-real-aggregate-corrected-v2" if aggregate else "P09-one-real-native-local-v1",authority_sha256=authority,children=hashes,budget={k:sum(v[k] for v in costs) for k in b.KEYS}))
    anchor=sha(arm);dbpath=root/"unified.sqlite";db=unified.open_db(dbpath);b.initialize(db);b.open_arm(db,arm,anchor,path,read_blob=read,admit_arm=lambda x:x==arm)
    actual=[];payloads=[];terms=[];inputs=[];neg=[]
    evidence=[bh,ix,rh]
    def call(i,head,verify_term,*,verify_input=lambda _:True):
        prior=None if i==0 else payloads[0];pr={} if i==0 else dict(prepare_payload=put(c.canonical(prior)),prepare_terminal=put(terms[0]))
        args=dict(read_blob=read,admit_arm=lambda x:x==arm,admit_child=lambda x:x==children[i])
        inp=invoke.inputs(arm,anchor,children[i],hashes[i],path,scope[i],impl,evidence,pr,**args)
        ident=unified.identity(invoke.NAME,inp)
        result=native.invoke(db,pcmroot,path,arm,anchor,children[i],hashes[i],scope[i],impl,evidence,prior,pr,head,**args,
            put=put,admit_attempt=lambda raw:json.loads(raw)["identity_sha256"]==ident,verify_inputs=lambda raw:raw==c.canonical(inp) and verify_input(raw),
            verify_terminal=verify_term,authorize_source=auth,binding=binding,observe=actual.append)
        if len(inputs)<=i:inputs.append(inp)
        return result
    def reject(label,fn):
        try:fn()
        except ValueError:neg.append(label)
        else:raise AssertionError(label)
    try:
        reject("input_authority",lambda:call(0,None,lambda _:True,verify_input=lambda _:False))
        z,t,ran=call(0,None,lambda _:True);c.need(ran,"P09 actual prepare")
        payloads.append(z);terms.append(t);h=json.loads(t)["reservation_sha256"]
        z,t,ran=call(1,h,lambda _:True);c.need(ran,"P09 actual mix")
        payloads.append(z);terms.append(t)
        c.need(len(actual)==2,"P09 two actual processes")
        db.close();db=unified.open_db(dbpath)
        for i,head0 in enumerate((None,h)):
            c.need(call(i,head0,lambda x:x==terms[i])==(payloads[i],terms[i],False),"P09 exact restart reuse")
        reject("terminal_authority",lambda:call(1,h,lambda _:False))
        c.need(len(actual)==2,"P09 no DSP redispatch")
        def verify(stage,z,t):
            i=("prepare","mix_cpu").index(stage);inp=inputs[i];identity=unified.identity(invoke.NAME,inp)
            a,actual_in=integrity.read(db,source["content_sha256"],invoke.NAME,identity,unified.identity)
            integrity.check_history(db,source["content_sha256"],invoke.NAME,identity,a,unified.identity)
            row=db.execute("SELECT state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(anchor,identity)).fetchone()
            return auth(source) and actual_in==inp and a==z==payloads[i] and row==("DONE",t) and t==terms[i] and json.loads(read(json.loads(t)["evidence_sha256"]))["payload_sha256"]==integrity.digest(z)
        extra=None
        if aggregate:
            import p09_aggregate_stem as combined
            extra,verify_extra,stage_stats=combined.execute(w,root,db,arm,anchor,path,source,children[2:],payloads[0],terms[0],pcmroot,json.loads(terms[1])["reservation_sha256"],evdir,ROOT,put=put,read=read,authorize=auth,verify_prepare=lambda z,t:verify("prepare",z,t))
            verify_cpu=verify
            def verify(stage,z,t):
                return verify_cpu(stage,z,t) if stage in ("prepare","mix_cpu") else verify_extra(db,stage,z,t)
            db.close();db=unified.open_db(dbpath)
            stage_stats["reopened_extra_terminals"]=sum(verify(stage,extra[k],extra[t]) for stage,k,t in (("demucs","gpu","gpu_terminal"),("stem_cpu","feature","feature_terminal")))
            c.need(stage_stats["reopened_extra_terminals"]==2,"P09 aggregate reopen")
        elif with_stems:
            import p09_retained_stem_delivery as retained
            extra,verify_extra=retained.open_retained(w,source,authorize=auth)
            verify_cpu=verify
            def verify(stage,z,t):
                return verify_cpu(stage,z,t) if stage in ("prepare","mix_cpu") else verify_extra(stage,z,t)
        target=root/"delivery";target.mkdir()
        started=time.monotonic()
        receipt=delivery.deliver(target,pcmroot,path,source,*payloads,*terms,ROOT/"docs/architecture/v020/song-assets",head,assets,authorize_source=auth,verify_attempt=verify,extra=extra)
        elapsed=time.monotonic()-started
        c.need(len(actual)==2 and db.execute("SELECT count(*) FROM sap_v2_trial_reservation WHERE arm=? AND state='DONE'",(anchor,)).fetchone()[0]==(4 if aggregate else 2),"P09 final stage ledger")
        o=payloads[1]["observation"];result=dict(scope="ONE_REAL_SOURCE_LOCAL_LIMITED_NATIVE_MIX",source_sha256=source["content_sha256"],clock=clock,
            interval=o["interval"],route=o["route"],beats=len(o["beats"]),chords=len(o["chords"]),labeled_chords=sum(x["label"] is not None for x in o["chords"]),
            arm_sha256=anchor,recipes=recipes,binding_sha256=bh,r04_index_sha256=ix,terminal_sha256=[sha(t) for t in terms],
            reserved=json.loads(arm)["budget"],observed=[json.loads(t)["observed"] for t in terms],process_seconds=[x["wall_seconds"] for x in actual],
            new_pcm_bytes=[x["retained_new_pcm_bytes"] for x in actual],actual_process_calls=2,cache_reopen_hits=2,delivery=receipt,delivery_seconds=elapsed,
            negative_controls=neg,provider_calls=0,asr_calls=0,gpu_calls=0,acceptedClaims=0)
        if with_stems or aggregate:
            import s04_final_evidence as final
            sealed=target/"published"/source["content_sha256"]/receipt["seal"]["build_id"]
            e=receipt["seal"];v=final.open_result(sealed,e["source_sha256"],e["build_id"],e["seal_sha256"],authorize=lambda s,b,h:auth(source) and (s,b,h)==(e["source_sha256"],e["build_id"],e["seal_sha256"]))
            c.need(all(v["roles"][r]["status"]=="PARTIAL" and v["roles"][r]["artifact_id"]==r and c.file_sha(sealed/v["roles"][r]["path"])==extra["gpu"]["stem_sha256"][r.removeprefix("stem_")] for r in extra["stem_files"]),"P09 sealed actual stems")
            result["scope"]="ONE_REAL_SOURCE_CPU_NATIVE_AND_RETAINED_GPU_P05_COMPOSED"
            result["retained_gpu_receipt"]=sha(c.canonical(extra["gpu"]))
            result["fresh_stem_artifacts"]=4
            result["retained_p05_artifacts"]=len(extra["assets"])
            result["same_arm_all_stages"]=False
            result["retained_scope"]="GPU prior ledger DONE; P05 prior direct execution"
        if aggregate:
            result.update(scope="ONE_REAL_SOURCE_FOUR_NATIVE_STAGES_SINGLE_ARM",same_arm_all_stages=True,retained_scope="NEW_ACTUAL_FOUR_STAGE_EXECUTION",gpu_calls=1,actual_process_calls=4,cache_reopen_hits=2,aggregate=stage_stats,prior_control_failure=prior_failure)
            result["terminal_sha256"] += [sha(extra["gpu_terminal"]),sha(extra["feature_terminal"])]
            result["observed"] += [json.loads(extra[k])["observed"] for k in ("gpu_terminal","feature_terminal")]
            result["retained_gpu_receipt"]=None
            (root/"aggregate-result.json").write_bytes(c.canonical(result))
        print("P09_NATIVE_ACTUAL",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        print("P09_NATIVE_FAILURE",json.dumps(dict(processes=[{k:o[k] for k in ("status","exit_code","wall_seconds","wait4_peak_rss_bytes","stderr_bytes_observed","retained_new_pcm_bytes")} for o in actual],states=db.execute("SELECT sequence,state FROM sap_v2_trial_reservation WHERE arm=?",(anchor,)).fetchall())),flush=True)
        raise
    finally:db.close()
if __name__=="__main__":
    if len(sys.argv)>4:
        w=P(sys.argv[1]);d=P(sys.argv[4]);c.need(d.parent.resolve()==w.resolve() and not d.exists(),"P09 fresh private run root");d.mkdir(mode=0o700)
        run(w,sys.argv[2],P(sys.argv[3]),d,with_stems=True,aggregate=len(sys.argv)>5 and sys.argv[5]=='aggregate')
    else:
        with tempfile.TemporaryDirectory(prefix="p09-native-") as d:run(P(sys.argv[1]),sys.argv[2],P(sys.argv[3]),P(d))
