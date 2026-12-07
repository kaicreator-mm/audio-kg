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

def run(w,head,evdir,root,with_stems=False):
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
    authority=put(c.canonical(dict(format="audio-kg-p09-local-scope/1",source=source,claim_comment=7464465721,original_admission=c.file_sha(old/"admission.json"),
        scope="LOCAL_LIMITED_NATIVE_CANDIDATE_ONLY",provider_calls=0,acceptedClaims=0)))
    children=[];recipes=[]
    for stage,sc,cost in zip(("prepare","mix_cpu"),scope,costs):
        recipe=put(c.canonical(dict(format="audio-kg-p09-native-recipe/1",stage=stage,source=source,scope=sc,implementation_sha256=impl,assets=assets,
            binding_sha256=bh,r04_index_sha256=ix,r04_matched_receipt_sha256=rh,route="FIXED_CQT_CANDIDATE" if stage=="mix_cpu" else "NATIVE_DECODE",acceptedClaims=0)))
        recipes.append(recipe)
        card=put(c.canonical(dict(format="audio-kg-trial-card/1",task=trial.TASKS[stage],stage=stage,recipe_sha256=recipe,
            source_sha256=source["content_sha256"],budget=cost,metrics=["native clock","bounded observed process costs","actual output bytes","no independent music accuracy"],decision_rule="limited local source candidate only")))
        children.append(trial.freeze(path,source,stage,recipe,card,authority,cost,read_blob=read,admit=lambda x:json.loads(x)["authority_sha256"]==authority,duration="long-360"))
    hashes=[sha(x) for x in children]
    arm=c.canonical(dict(format=b.P09_FORMAT,kind="QUALIFICATION_ARM",source=source,arm_ref="P09-one-real-native-local-v1",authority_sha256=authority,children=hashes,budget={k:sum(v[k] for v in costs) for k in b.KEYS}))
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
        if with_stems:
            import p09_retained_stem_delivery as retained
            extra,verify_extra=retained.open_retained(w,source,authorize=auth)
            verify_cpu=verify
            def verify(stage,z,t):
                return verify_cpu(stage,z,t) if stage in ("prepare","mix_cpu") else verify_extra(stage,z,t)
        target=root/"delivery";target.mkdir()
        started=time.monotonic()
        receipt=delivery.deliver(target,pcmroot,path,source,*payloads,*terms,ROOT/"docs/architecture/v020/song-assets",head,assets,authorize_source=auth,verify_attempt=verify,extra=extra)
        elapsed=time.monotonic()-started
        c.need(len(actual)==2 and db.execute("SELECT count(*) FROM sap_v2_trial_reservation WHERE arm=? AND state='DONE'",(anchor,)).fetchone()[0]==2,"P09 final stage ledger")
        o=payloads[1]["observation"];result=dict(scope="ONE_REAL_SOURCE_LOCAL_LIMITED_NATIVE_MIX",source_sha256=source["content_sha256"],clock=clock,
            interval=o["interval"],route=o["route"],beats=len(o["beats"]),chords=len(o["chords"]),labeled_chords=sum(x["label"] is not None for x in o["chords"]),
            arm_sha256=anchor,recipes=recipes,binding_sha256=bh,r04_index_sha256=ix,terminal_sha256=[sha(t) for t in terms],
            reserved=json.loads(arm)["budget"],observed=[json.loads(t)["observed"] for t in terms],process_seconds=[x["wall_seconds"] for x in actual],
            new_pcm_bytes=[x["retained_new_pcm_bytes"] for x in actual],actual_process_calls=2,cache_reopen_hits=2,delivery=receipt,delivery_seconds=elapsed,
            negative_controls=neg,provider_calls=0,asr_calls=0,gpu_calls=0,acceptedClaims=0)
        if with_stems:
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
        print("P09_NATIVE_ACTUAL",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        print("P09_NATIVE_FAILURE",json.dumps(dict(processes=[{k:o[k] for k in ("status","exit_code","wall_seconds","wait4_peak_rss_bytes","stderr_bytes_observed","retained_new_pcm_bytes")} for o in actual],states=db.execute("SELECT sequence,state FROM sap_v2_trial_reservation WHERE arm=?",(anchor,)).fetchall())),flush=True)
        raise
    finally:db.close()
if __name__=="__main__":
    if len(sys.argv)>4:
        w=P(sys.argv[1]);d=P(sys.argv[4]);c.need(d.parent.resolve()==w.resolve() and not d.exists(),"P09 fresh private run root");d.mkdir(mode=0o700)
        run(w,sys.argv[2],P(sys.argv[3]),d,with_stems=True)
    else:
        with tempfile.TemporaryDirectory(prefix="p09-native-") as d:run(P(sys.argv[1]),sys.argv[2],P(sys.argv[3]),P(d))
