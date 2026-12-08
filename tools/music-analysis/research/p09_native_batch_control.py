"""Actual two admitted real-song local CPU stage-major control, R8.1 P09.
Private source-local storage, same P09A native worker and delivery, no GPU,
provider, ASR, production promotion or new rights. Foreground single writer.
"""
import pathlib,json,os,sys,time
import sap,unified
import sap_v2_contract as c
import pipeline_v2_intent as intent
import pipeline_v2_trial as trial
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_invoke as invoke
import pipeline_v2_mix_features as mix
import scoped_module_binding as binder
import p09_native_mix as native
import p09_native_delivery as delivery
import p09_stage_major_admission as sched
from knowledge_consumption import integrity
P=pathlib.Path;ROOT=P(__file__).resolve().parents[3];D=ROOT/"docs/architecture/v020/sap-v2";sha=b.sha
def run(w,head,evdir,root):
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
    retained=w/"s04-retained-254-1f4b2538"
    c.need(c.file_sha(retained/"delivery-receipt.json")=="19daf25d8d3e199f957dedac97f5da4feb0287033f241dde67c04c87d2a0bdea","P09 retained exact source clocks")
    oldrows={x["parent"]["source_sha256"]:x["parent"] for x in sap.read_json(retained/"delivery-receipt.json")["rows"]}
    rows=[]
    for f in files:
        path=sap.safe(old/"sources",f["file"]);source=intent.source_identity(path,f["sha256"],f["id"],{})
        s=source["content_sha256"];row=oldrows[s];pkg=retained/"published"/s/row["build_id"]
        c.need(sap.verify(pkg,expected_seal=row["seal_sha256"])==row["build_id"],"P09 retained clock seal")
        conn=sap.ro(pkg/"manifest.sqlite")
        try:rate,frames,channels=conn.execute("SELECT sample_rate_hz,frame_count,source_channels FROM package").fetchone()
        finally:conn.close()
        clock=dict(sample_rate_hz=rate,frame_count=frames,source_channels=channels)
        rows.append(dict(path=path,source=source,clock=clock,costs={"prepare":dict(wall_seconds=100,host_bytes=4*1024**3,gpu_bytes=0,output_bytes=70*1024**2,provider_calls=0),"mix_cpu":dict(wall_seconds=120,host_bytes=4*1024**3,gpu_bytes=0,output_bytes=40*1024**2,provider_calls=0)},authority=dict(format="audio-kg-p09-local-scope/1",source=source,claim_comment=7471985771,original_admission=c.file_sha(old/"admission.json"),scope="LOCAL_LIMITED_NATIVE_CPU_BATCH_ONLY",provider_calls=0,acceptedClaims=0)))
    return run_batch(w,head,evdir,root,rows,authorize=lambda row:row in rows and c.file_sha(row["path"])==row["source"]["content_sha256"],arm_ref="P09-two-real-CPU-stage-major-v1",result_scope="TWO_ADMITTED_REAL_SOURCES_CPU_ONLY_LIMITED",slots=2,output_capacity=70*1024**2)

def batch_clock_gate(clock, *, geometry_profile="R81_STEREO", authority=None):
    """Keep R8.1 default intact; only the explicit R8.2 dev canary may add mono."""
    c.clock_check(clock)
    rate,frames,channels=(clock[k] for k in ("sample_rate_hz","frame_count","source_channels"))
    if geometry_profile=="R81_STEREO":
        c.need(rate==44100 and channels==2 and frames>=20*rate,"P09 bounded historical input clock")
    elif geometry_profile=="R82_DEV_CANARY":
        c.need(rate==44100 and channels in (1,2) and 20*rate<=frames<=360*rate
               and isinstance(authority,dict) and authority.get("format")=="audio-kg-r82-dev-canary-scope/1"
               and authority.get("clock")==clock and authority.get("ordinal") in (1,2,3,4)
               and authority.get("acceptedClaims")==0,"P09 R8.2 bounded canary input")
    elif geometry_profile=="R82_DEV_13_20":
        c.need(rate in (44100,48000) and channels==2 and 20*rate<=frames<=360*rate
               and isinstance(authority,dict) and authority.get("format")=="audio-kg-r82-development-wave/1"
               and authority.get("clock")==clock and authority.get("ordinal") in range(13,21)
               and (rate!=48000 or authority.get("ordinal") in (13,19))
               and frames*channels*4<=128*1024**2
               and authority.get("acceptedClaims")==0,"P09 R8.2 bounded 48k development wave")
    elif geometry_profile=="R82_DEV_21_24":
        c.need(rate in (44100,48000) and channels==2 and 20*rate<=frames<=360*rate
               and isinstance(authority,dict) and authority.get("format")=="audio-kg-r82-development-wave/1"
               and authority.get("clock")==clock and authority.get("ordinal") in range(21,25)
               and (rate!=48000 or authority.get("ordinal")==23)
               and frames*channels*4<=128*1024**2
               and authority.get("acceptedClaims")==0,"P09 R8.2 bounded second-batch canary")
    elif geometry_profile=="R82_DEV_25_40":
        c.need(rate in (44100,48000) and channels==2 and 20*rate<=frames<=360*rate
               and isinstance(authority,dict) and authority.get("format")=="audio-kg-r82-development-wave/1"
               and authority.get("clock")==clock and authority.get("ordinal") in range(25,41)
               and (rate!=48000 or authority.get("ordinal") in (26,33,40))
               and frames*channels*4<=128*1024**2
               and authority.get("acceptedClaims")==0,"P09 R8.2 bounded second-batch continuation")
    elif geometry_profile=="R82_DEV_41_60":
        n=authority.get("ordinal") if isinstance(authority,dict) else None
        expected=(22050,2) if n==41 else (44100,1) if n==51 else (48000,2) if n in (53,55) else (44100,2)
        c.need(type(n) is int and n in range(41,61) and (rate,channels)==expected and 20*rate<=frames<=360*rate
               and authority.get("format")=="audio-kg-r82-development-wave/1" and authority.get("clock")==clock
               and frames*channels*4<=128*1024**2 and authority.get("acceptedClaims")==0,"P09 R8.2 third batch exact geometry")
    elif geometry_profile=="R82_B4_ENGINEERING":
        c.need(isinstance(authority,dict) and authority.get("format")=="audio-kg-r82-b4-engineering-wave/1"
               and type(authority.get("ordinal")) is int and 61<=authority["ordinal"]<=80
               and authority.get("clock")==clock and authority.get("partition_candidate_sha256")=="ac225b689df822f5cb5a63c2ebdab9953f6c185dcad919d6d5b7a4502d21ba68"
               and authority.get("scope")=="ENGINEERING_FEEDBACK_ONLY" and authority.get("acceptedClaims")==0
               and rate in (22050,44100,48000) and channels in (1,2) and 20*rate<=frames<=360*rate
               and frames*channels*4<=128*1024**2,"P09 B4 bounded engineering input")
    elif geometry_profile=="R82_E01_ENGINEERING":
        c.need(isinstance(authority,dict) and authority.get("format")=="audio-kg-r82-e01-engineering-wave/1"
               and type(authority.get("ordinal")) is int and 1<=authority["ordinal"]<=20
               and authority.get("batch")=="E01" and authority.get("membership_sha256")=="833de103460e602d7751641bb46b67d9be50609a4d3315a018939644e89dcefc"
               and authority.get("clock")==clock and authority.get("partition_candidate_sha256")=="ac225b689df822f5cb5a63c2ebdab9953f6c185dcad919d6d5b7a4502d21ba68"
               and authority.get("scope")=="ENGINEERING_FEEDBACK_ONLY" and authority.get("acceptedClaims")==0
               and rate in (22050,44100,48000) and channels in (1,2) and 20*rate<=frames<=360*rate
               and frames*channels*4<=128*1024**2,"P09 E01 bounded engineering input")
    elif geometry_profile=="R82_E02_ENGINEERING":
        c.need(isinstance(authority,dict) and authority.get("format")=="audio-kg-r82-e02-engineering-wave/1"
               and type(authority.get("ordinal")) is int and 1<=authority["ordinal"]<=20
               and authority.get("batch")=="E02" and authority.get("membership_sha256")=="ca3c74a1e1bd490e16b6329bf17ee0f6e686d0fdd19dfda3423edabe6f84214d"
               and authority.get("clock")==clock and authority.get("partition_candidate_sha256")=="ac225b689df822f5cb5a63c2ebdab9953f6c185dcad919d6d5b7a4502d21ba68"
               and authority.get("scope")=="ENGINEERING_FEEDBACK_ONLY" and authority.get("acceptedClaims")==0
               and rate in (22050,44100,48000) and channels in (1,2) and 20*rate<=frames<=360*rate
               and frames*channels*4<=128*1024**2,"P09 E02 bounded engineering input")
    elif geometry_profile=="R82_E03_ENGINEERING":
        c.need(isinstance(authority,dict) and authority.get("format")=="audio-kg-r82-e03-engineering-wave/1"
               and type(authority.get("ordinal")) is int and 1<=authority["ordinal"]<=20
               and authority.get("batch")=="E03" and authority.get("membership_sha256")=="7e31b642caeb010c9803e86604d3c3b336307dbaa8f620336625aa2a759b91b2"
               and authority.get("clock")==clock and authority.get("partition_candidate_sha256")=="ac225b689df822f5cb5a63c2ebdab9953f6c185dcad919d6d5b7a4502d21ba68"
               and authority.get("scope")=="ENGINEERING_FEEDBACK_ONLY" and authority.get("acceptedClaims")==0
               and rate in (22050,44100,48000) and channels in (1,2) and 20*rate<=frames<=360*rate
               and frames*channels*4<=128*1024**2,"P09 E03 bounded engineering input")
    elif geometry_profile=="R82_E04_ENGINEERING":
        c.need(isinstance(authority,dict) and authority.get("format")=="audio-kg-r82-e04-engineering-wave/1"
               and type(authority.get("ordinal")) is int and 1<=authority["ordinal"]<=20
               and authority.get("batch")=="E04" and authority.get("membership_sha256")=="4cea625b7c0660f91b5a1254ed02ff1fa3a1358a3f6d565e3effe9871b19ddec"
               and authority.get("clock")==clock and authority.get("partition_candidate_sha256")=="ac225b689df822f5cb5a63c2ebdab9953f6c185dcad919d6d5b7a4502d21ba68"
               and authority.get("scope")=="ENGINEERING_FEEDBACK_ONLY" and authority.get("acceptedClaims")==0
               and rate in (22050,44100,48000) and channels in (1,2) and 20*rate<=frames<=360*rate
               and frames*channels*4<=128*1024**2,"P09 E04 bounded engineering input")
    elif geometry_profile=="R82_E05_ENGINEERING":
        c.need(isinstance(authority,dict) and authority.get("format")=="audio-kg-r82-e05-engineering-wave/1"
               and type(authority.get("ordinal")) is int and 1<=authority["ordinal"]<=20
               and authority.get("batch")=="E05" and authority.get("membership_sha256")=="89b4ab205ebd3a03d6e8976ef2e3d2e6e4c77ef6f11c6537a6a1d3cdb62a4751"
               and authority.get("clock")==clock and authority.get("partition_candidate_sha256")=="ac225b689df822f5cb5a63c2ebdab9953f6c185dcad919d6d5b7a4502d21ba68"
               and authority.get("scope")=="ENGINEERING_FEEDBACK_ONLY" and authority.get("acceptedClaims")==0
               and rate in (22050,44100,48000) and channels in (1,2) and 20*rate<=frames<=360*rate
               and frames*channels*4<=128*1024**2,"P09 E05 bounded engineering input")
    elif geometry_profile=="R82_E06_ENGINEERING":
        c.need(isinstance(authority,dict) and authority.get("format")=="audio-kg-r82-e06-engineering-wave/1"
               and type(authority.get("ordinal")) is int and 1<=authority["ordinal"]<=20
               and authority.get("batch")=="E06" and authority.get("membership_sha256")=="3127ed3c7252ac4217e8af21a8dd6009bad44447590b6117e25ee28bb628beea"
               and authority.get("clock")==clock and authority.get("partition_candidate_sha256")=="ac225b689df822f5cb5a63c2ebdab9953f6c185dcad919d6d5b7a4502d21ba68"
               and authority.get("scope")=="ENGINEERING_FEEDBACK_ONLY" and authority.get("acceptedClaims")==0
               and rate in (22050,44100,48000) and channels in (1,2) and 20*rate<=frames<=360*rate
               and frames*channels*4<=128*1024**2,"P09 E06 bounded engineering input")
    elif geometry_profile=="R82_E07_ENGINEERING":
        c.need(isinstance(authority,dict) and authority.get("format")=="audio-kg-r82-e07-engineering-wave/1"
               and type(authority.get("ordinal")) is int and 1<=authority["ordinal"]<=20
               and authority.get("batch")=="E07" and authority.get("membership_sha256")=="c46b467175d4931e22ac4021231b9e54ae1fd6d6181df78292a89804135d0fea"
               and authority.get("clock")==clock and authority.get("partition_candidate_sha256")=="ac225b689df822f5cb5a63c2ebdab9953f6c185dcad919d6d5b7a4502d21ba68"
               and authority.get("scope")=="ENGINEERING_FEEDBACK_ONLY" and authority.get("acceptedClaims")==0
               and rate in (22050,44100,48000) and channels in (1,2) and 20*rate<=frames<=360*rate
               and frames*channels*4<=128*1024**2,"P09 E07 bounded engineering input")
    else:raise ValueError("P09 geometry profile")

def run_batch(w,head,evdir,root,rows,*,authorize,arm_ref,result_scope,slots,output_capacity,freeze_only=False,extra_assets=None,geometry_profile="R81_STEREO"):
    """Shared actual batch execution. Caller must authenticate fresh scope; freeze is not dispatch."""
    c.need(callable(authorize) and 1<=len(rows)<=4 and len({r["source"]["content_sha256"] for r in rows})==len(rows) and all(authorize(r) is True for r in rows),"P09 batch source authority")
    c.need(all(set(r["costs"])=={"prepare","mix_cpu"} and all(v["gpu_bytes"]==v["provider_calls"]==0 and v["host_bytes"]<=4*1024**3 and v["output_bytes"]<=output_capacity for v in r["costs"].values()) for r in rows),"P09 bounded CPU batch")
    store=root/"objects";store.mkdir()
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
    binding=binder.bind(fragments,list(mix.REQUIRED.items()),read_asset=lambda p:(ROOT/p).read_bytes(),read_evidence=read,authorize=lambda raw:json.loads(raw)["scope"]=="ADAPTATION_EVALUATION_ONLY")
    bh=put(binding);ixraw=(D/"R04-UNIFIED-TECHNICAL-INDEX.json").read_bytes();ix=put(ixraw)
    record=json.loads(ixraw)["records"]["COMBO-R04-MATCHED@1"]
    c.need(record["state"]=="LIMITED" and record["scope"]=="RETAINED_LOCAL","P09 limited route")
    rh="0ebf0f04afbdecf02c4ba1aea171efca7ca756d1f5311904bb0a5462f0cf32bd"
    c.need(put((evdir/rh).read_bytes())==rh,"P09 matched actual evidence")
    impl=put(native.WORKER.read_bytes());evidence=[bh,ix,rh]
    assets={p:c.file_sha(ROOT/p) for p in (
        "pipelines/music-analysis/song_assets/p09_native_mix.py","pipelines/music-analysis/song_assets/p09_native_delivery.py",
        "pipelines/music-analysis/song_assets/p09_stage_major_admission.py","pipelines/music-analysis/song_assets/pipeline_v2_prepare.py",
        "pipelines/music-analysis/song_assets/pipeline_v2_pcm.py","pipelines/music-analysis/song_assets/pipeline_v2_mix_features.py",
        "pipelines/music-analysis/song_assets/source_clock.py","tools/music-analysis/research/p09_native_batch_control.py")}
    if extra_assets:assets.update(extra_assets)
    dbpath=root/"unified.sqlite";db=None if freeze_only else unified.open_db(dbpath)
    if db is not None:b.initialize(db)
    states={};order=[];controls=[]
    for row in rows:
        path=row["path"];source=row["source"];s=source["content_sha256"];clock=row["clock"]
        rate,frames,channels=(clock[k] for k in ("sample_rate_hz","frame_count","source_channels"))
        batch_clock_gate(clock,geometry_profile=geometry_profile,authority=row["authority"])
        c.need(authorize(row) is True,"P09 bounded real input authority")
        pcmroot=root/s;pcmroot.mkdir(mode=0o700)
        authority=put(c.canonical(row["authority"]))
        children={};scopes={};costs={}
        for stage,end in (("prepare",frames),("mix_cpu",20*rate)):
            cost=row["costs"][stage]
            sc=dict(track="mix",clock=clock,start_frame=0,end_frame=end);scopes[stage]=sc;costs[stage]=cost
            recipe=put(c.canonical(dict(format="audio-kg-p09-native-recipe/1",stage=stage,source=source,scope=sc,implementation_sha256=impl,assets=assets,binding_sha256=bh,r04_index_sha256=ix,r04_matched_receipt_sha256=rh,route="NATIVE_DECODE" if stage=="prepare" else "FIXED_CQT_CANDIDATE",acceptedClaims=0)))
            card=put(c.canonical(dict(format="audio-kg-trial-card/1",task=trial.TASKS[stage],stage=stage,recipe_sha256=recipe,source_sha256=s,budget=cost,metrics=["actual bounded native worker","exact source and output","no independent music accuracy"],decision_rule="limited local batch CPU candidate")))
            child=trial.freeze(path,source,stage,recipe,card,authority,cost,read_blob=read,admit=lambda x:json.loads(x)["authority_sha256"]==authority,duration="long-360")
            put(child);children[stage]=child
        arm=c.canonical(dict(format=b.P09_FORMAT,kind="QUALIFICATION_ARM",source=source,arm_ref=arm_ref,authority_sha256=authority,children=[sha(x) for x in children.values()],budget={k:sum(v[k] for v in costs.values()) for k in b.KEYS}))
        anchor=put(arm)
        if db is not None:b.open_arm(db,arm,anchor,path,read_blob=read,admit_arm=lambda x:x==arm and authorize(row) is True)
        states[anchor]=dict(row=row,arm=arm,source=source,path=path,clock=clock,children=children,scopes=scopes,pcmroot=pcmroot,payloads={},terms={},inputs={},observations=[])
    if freeze_only:
        return dict(format="audio-kg-p09-batch-frozen/1",head=head,arm_ref=arm_ref,scope=result_scope,assets=assets,binding_sha256=bh,r04_index_sha256=ix,matched_receipt_sha256=rh,implementation_sha256=impl,arms=[dict(source_sha256=st["source"]["content_sha256"],arm_sha256=a,children={k:sha(v) for k,v in st["children"].items()}) for a,st in states.items()],acceptedClaims=0)
    def auth(st,s):return s==st["source"] and authorize(st["row"]) is True and c.file_sha(st["path"])==s["content_sha256"]
    def entries(stage):
        return [dict(arm=st["arm"],anchor=a,path=st["path"],child=st["children"][stage],read_blob=read,admit_arm=lambda x,st=st:x==st["arm"] and auth(st,st["source"]),admit_child=lambda x,st=st:x==st["children"][stage]) for a,st in states.items()]
    def call(st,anchor,stage,expected_head,verify_term):
        ch=st["children"][stage];prior=st["payloads"].get("prepare") if stage!="prepare" else None
        pr={} if prior is None else dict(prepare_payload=put(c.canonical(prior)),prepare_terminal=put(st["terms"]["prepare"]))
        args=dict(read_blob=read,admit_arm=lambda x:x==st["arm"],admit_child=lambda x:x==ch)
        inp=invoke.inputs(st["arm"],anchor,ch,sha(ch),st["path"],st["scopes"][stage],impl,evidence,pr,**args)
        identity=unified.identity(invoke.NAME,inp)
        z,t,ran=native.invoke(db,st["pcmroot"],st["path"],st["arm"],anchor,ch,sha(ch),st["scopes"][stage],impl,evidence,prior,pr,expected_head,**args,put=put,admit_attempt=lambda raw:json.loads(raw)["identity_sha256"]==identity,verify_inputs=lambda raw:raw==c.canonical(inp),verify_terminal=verify_term,authorize_source=lambda s:auth(st,s),binding=binding,observe=st["observations"].append)
        st["inputs"][stage]=inp
        return z,t,ran
    def dispatch(e,row):
        st=states[e["anchor"]];stage=json.loads(e["child"])["stage"]
        z,t,ran=call(st,e["anchor"],stage,row["expected_head"],lambda _:True)
        c.need(ran,"P09 actual fresh native batch")
        st["payloads"][stage]=z;st["terms"][stage]=t;order.append([stage,st["source"]["content_sha256"]])
        return t
    opts=dict(slots=dict(cpu=slots,gpu=0,provider=0),capacity=dict(host_bytes=4*1024**3,gpu_bytes=0,output_bytes=output_capacity),max_batch=len(rows))
    try:
        # Capacity fits only one fresh child per pass. Two stage-major passes
        # per phase; no implicit GPU/provider work.
        for stage in ("prepare","mix_cpu"):
            for i in range(len(rows)):
                result=sched.run_native_phase(db,entries(stage),stage,invoke_child=dispatch,**opts)
                c.need(len(result["completed"])==1,"P09 actual stage batch backpressure")
                controls.append(dict(stage=stage,completed=len(result["completed"]),blocked=[x["reason"] for x in result["blocked"]]))
        c.need([v[0] for v in order]==["prepare"]*len(rows)+["mix_cpu"]*len(rows),"P09 actual stage-major order")
        db.close();db=unified.open_db(dbpath)
        results=[]
        for a,st in states.items():
            for stage in ("prepare","mix_cpu"):
                z,t,ran=call(st,a,stage,None,lambda x:x==st["terms"][stage])
                c.need(not ran and z==st["payloads"][stage] and t==st["terms"][stage],"P09 exact batch reopen")
            c.need(len(st["observations"])==2,"P09 no native repeat")
            def verify(stage,z,t):
                inp=st["inputs"][stage];identity=unified.identity(invoke.NAME,inp)
                actual,actual_in=integrity.read(db,st["source"]["content_sha256"],invoke.NAME,identity,unified.identity)
                integrity.check_history(db,st["source"]["content_sha256"],invoke.NAME,identity,actual,unified.identity)
                row=db.execute("SELECT state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(a,identity)).fetchone()
                return auth(st,st["source"]) and actual==z==st["payloads"][stage] and actual_in==inp and row==("DONE",t) and t==st["terms"][stage] and json.loads(read(json.loads(t)["evidence_sha256"]))["payload_sha256"]==integrity.digest(z)
            target=st["pcmroot"].parent/("delivery-"+st["source"]["content_sha256"]);target.mkdir()
            p=st["payloads"];t=st["terms"]
            receipt=delivery.deliver(target,st["pcmroot"],st["path"],st["source"],p["prepare"],p["mix_cpu"],t["prepare"],t["mix_cpu"],ROOT/"docs/architecture/v020/song-assets",head,assets,authorize_source=lambda s:auth(st,s),verify_attempt=verify)
            o=p["mix_cpu"]["observation"]
            results.append(dict(source_sha256=st["source"]["content_sha256"],arm_sha256=a,clock=st["clock"],interval=o["interval"],beats=len(o["beats"]),chords=len(o["chords"]),terminal_sha256=[sha(t[k]) for k in ("prepare","mix_cpu")],observed=[json.loads(t[k])["observed"] for k in ("prepare","mix_cpu")],process_seconds=[o["wall_seconds"] for o in st["observations"]],seal=receipt["seal"],knowledge_queries=receipt["knowledge_queries"],render=receipt["render"],cache_reopen_hits=2))
        c.need(db.execute("SELECT count(*) FROM sap_v2_trial_reservation WHERE state='DONE'").fetchone()[0]==2*len(rows),"P09 batch ledger")
        result=dict(format="audio-kg-p09-real-native-batch-result/1",scope=result_scope,rows=results,order=order,controls=controls,actual_calls=2*len(rows),cache_reopen_hits=2*len(rows),gpu_calls=0,asr_calls=0,provider_calls=0,acceptedClaims=0)
        (root/"batch-result.json").write_bytes(c.canonical(result))
        print("P09_BATCH_ACTUAL",json.dumps(result,sort_keys=True),flush=True)
        return result
    finally:db.close()
if __name__=="__main__":
    w=P(sys.argv[1]);root=P(sys.argv[4]);c.need(root.parent.resolve()==w.resolve() and not root.exists(),"P09 fresh private batch root");root.mkdir(mode=0o700)
    run(w,sys.argv[2],P(sys.argv[3]),root)
