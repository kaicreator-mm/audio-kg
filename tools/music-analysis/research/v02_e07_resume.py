"""Exact E07 suffix-only recovery after remote SSH disconnect.
Original production and candidate code stays at SOURCE_HEAD. Recovery orchestration
is separately versioned, with a pinned read-only prefix and unchanged admission.
"""
from v02_b4_engineering import *
import v02_b4_engineering as common
import v02_e07_engineering as engine
import v02_b4_feedback_consume as consumer_common
import v02_e07_feedback_consume as consumer
import v02_extension_feedback_readback as readback
SOURCE_HEAD="3a0de8495ec6be0571cd0e36ec7f96f8ecb18fbd"
SNAP=json.loads("{\"admission\":\"9dd34fa71c577b9c5578ee8691e7481bf7e9421978b698cb30c2b1679061735f\",\"feedback\":false,\"live\":[],\"root_exists\":true,\"terminal\":null,\"waves\":[{\"attempts\":6,\"clock_receipts\":4,\"files\":{\"batch-result.json\":\"faf3f3fd062e7c832df2f692af01c3ad2a786c8b367469afde1359ad39afb2dd\",\"candidate-tools/result.private.json\":\"759662b96b9b6e8c1f949a8eae9286920db5283a04729f7387b5000cf196c0e3\",\"native-clocks.private.json\":\"cd2f54c876395c8130e6060bf632932d1e0f156d5354e39702319ccea7440257\",\"plan.private.json\":\"51078e48c7951ddf1b3e7a0f889023b14a41ccd031dbe7c2d8144c50ef52b663\",\"summary.private.json\":\"b8f72345755fb3f2bd8116468e460365c2915989e3d37a537b6e8434852fe29a\"},\"name\":\"wave-1\",\"valid\":[1,2,3,4]},{\"attempts\":6,\"clock_receipts\":4,\"files\":{\"batch-result.json\":\"09bcb6f6d6bfcf305e3403e7694805cdc25c00149ddb64f0161242cf4b272756\",\"candidate-tools/result.private.json\":\"afb6c742a5a3273fb370f43761c34f5299b37cfc1136eae7c5d8491fd463976f\",\"native-clocks.private.json\":\"6da656796bd0f75b27b69fa927680811044bd172524f026771bcbbf2d8b50cfd\",\"plan.private.json\":\"f4df722329cbfd6a77d291d608b7058d1820fd3b08b41ccb7f081b47f63982f9\",\"summary.private.json\":\"1068b87c2f4c23a79b539cd0164db506e4a1f798daa7db30a36ce8351307cc8a\"},\"name\":\"wave-5\",\"valid\":[5,6,7,8]},{\"attempts\":6,\"clock_receipts\":4,\"files\":{\"batch-result.json\":\"80f6755b4acccb964e0c27dad42ef9ba0779ad60d3847e777de6e082a38e753e\",\"candidate-tools/result.private.json\":\"f742604bee563f6a7c715f1ae8a49fc8849118ea3a69e5b56bb5f4d872d57824\",\"native-clocks.private.json\":\"c48cf2fd1e26a60ec65c72b6876bd8ed3a75d9644077fdc3c4ee23142250083e\",\"plan.private.json\":\"11db719b6bd545590d373cbb36159a67763e832b05356caeb305daf120672aad\",\"summary.private.json\":\"2cb4f872089644b391f2b5cb905eea430790cc75087cfeadebe7b21629528bae\"},\"name\":\"wave-9\",\"valid\":[9,10,11,12]}]}")
def prefix_readback(dest,head,selected,a):
    c.need(sorted(d.name for d in dest.glob("wave-*"))==["wave-1","wave-5","wave-9"],"exact completed prefix; refuse partial/extra waves")
    results=[];native_output=0;native_wall=0
    for item in SNAP["waves"]:
        d=dest/item["name"];s=int(d.name.split("-")[1])
        loaded={n:e.load_pinned(d/n,h) for n,h in item["files"].items()}
        z=loaded["summary.private.json"];b=loaded["batch-result.json"];p=loaded["plan.private.json"];ca=loaded["candidate-tools/result.private.json"];cl=loaded["native-clocks.private.json"]
        ords=list(range(s,s+4))
        c.need(z["start"]==s and z["valid"]==ords==item["valid"]==[r["ordinal"] for r in cl] and z["actual_calls"]==8 and z["candidate_calls"]==6,"prefix fixed complete wave")
        for row in cl:
            q=d/("clock-%02d.private.json"%row["ordinal"]);c.need(q.is_file() and json.loads(q.read_bytes())==row,"individual clock readback")
        for key,name in (("clock_sha256","native-clocks.private.json"),("plan_sha256","plan.private.json"),("batch_sha256","batch-result.json"),("candidate_sha256","candidate-tools/result.private.json")):
            c.need(z[key]==item["files"][name],"summary cross receipt")
        c.need(p["head"]==ca["head"]==head and ca["batch_sha256"]==z["batch_sha256"] and [r["source_sha256"] for r in b["rows"]]==selected[s-1:s+3],"prefix exact lineage")
        tasks=[(n,0) for n in ords]+[(s,1),(s,2)]
        c.need(len(z["stats"])==len(ca["rows"])==6 and len(list((d/"candidate-tools").glob("attempt-*.json")))==6,"prefix attempts")
        for (n,k),row,stat in zip(tasks,ca["rows"],z["stats"]):
            o=json.loads((d/"candidate-tools"/("attempt-%02d-%d.json"%(n,k))).read_bytes())
            c.need(o["status"]=="DONE" and o["payload"]==row["result"] and row["observed"]=={key:o[key] for key in ("wall_seconds","wait4_peak_rss_bytes","stdout_bytes_observed","stderr_bytes_observed")} and stat["ordinal"]==n and stat["section"]==k and stat["wall_seconds"]==o["wall_seconds"] and stat["peak_rss"]==o["wait4_peak_rss_bytes"],"attempt readback")
        for r in b["rows"]:
            clock=r["clock"];budget=bc.clock_budget(clock["frame_count"],clock["sample_rate_hz"],clock["source_channels"]);native_output+=budget["prepare_output_bytes"]+budget["mix_output_bytes"];native_wall+=220
        results.append(z)
    partial=dict(waves=results,candidate_calls=18,clock_calls=12)
    loaded=consumer_common.load_members(dest,partial,selected,list(range(1,13)),head=head,cohort="E07_ENGINEERING",first=1,batch_id="e07",prior_clocks=0)
    c.need(len(loaded[1])==12 and len(loaded[2])==18 and native_output<=a["native_output_cap"] and native_wall<=a["native_wall_cap"],"prefix actual readback and cap")
    print("E07_PREFIX_REUSED 12 18",flush=True)
    return results,native_output,native_wall,18,12
def resume_members(w,ev,dest,head,raw,pin,a,selected_all,*,profile,membership_pin,worker_path,recovery_head):
    """Common stage-major engineering execution; wrappers authenticate exact membership."""
    c.need(profile in ("R82_B4_ENGINEERING","R82_E01_ENGINEERING","R82_E02_ENGINEERING","R82_E03_ENGINEERING","R82_E04_ENGINEERING","R82_E05_ENGINEERING","R82_E06_ENGINEERING","R82_E07_ENGINEERING") and len(selected_all)==len(set(selected_all))==20,"explicit engineering scope")
    extension=profile!="R82_B4_ENGINEERING"
    starts=(1,5,9,13,17) if extension else STARTS
    first=starts[0];batch_id={"R82_B4_ENGINEERING":"b4","R82_E01_ENGINEERING":"e01","R82_E02_ENGINEERING":"e02","R82_E03_ENGINEERING":"e03","R82_E04_ENGINEERING":"e04","R82_E05_ENGINEERING":"e05","R82_E06_ENGINEERING":"e06","R82_E07_ENGINEERING":"e07"}[profile]
    scope="R82_"+batch_id.upper()+"_ENGINEERING_BASELINE_ACTUAL"
    c.need(profile=="R82_E07_ENGINEERING" and head==SOURCE_HEAD and pin==SNAP["admission"] and dest.parent.resolve()==w.resolve() and dest.is_dir() and not (dest/"result.private.json").exists(),"exact interrupted E07 root")
    z=e.load_pinned(w/"v02-b0-intake-244-b09fc6d2/intake.private.json",e.PIN)
    if batch_id=="e07":
        import v02_e07_proposal as fresh
        z=fresh.inputs(w)[-1]["intake_view"]
    by={r["source_sha256"]:r for r in e.source_rows(z)}
    root=P(z["root"]);c.need(root==P("/mnt/e/Music/MM"),"B4 local root")
    cfg=sap.read_json(w/"config-7f8ca05.json");lock=P(cfg["locks"]["akg_manual"])
    c.need(lock.is_file() and not lock.is_symlink(),"manual lock")
    with lock.open("rb") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        mem=int(next(x.split()[1] for x in P("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")))*1024
        c.need(mem>=6*1024**3 and shutil.disk_usage(w).free>=12*1024**3,"B4 resources")
        c.need((dest/"controller-admission.json").read_bytes()==raw,"unchanged admission")
        results,native_output,native_wall,candidate_calls,clocks=prefix_readback(dest,head,selected_all,a)
        failures=[]
        for start in starts[3:]:
            ords=list(range(start,start+4));selected=selected_all[start-first:start-first+4]
            wave=dest/("wave-"+str(start));wave.mkdir(mode=0o700);rows=[];valid=[];clock_receipts=[]
            for n,h in zip(ords,selected):
                r=by[h];m=r["metadata"];path=root/r["path"]
                c.need(path.resolve().is_relative_to(root.resolve()) and not path.is_symlink() and list(i.stamp(path))==r["stamp"],"B4 source drift")
                rate,ch=m["rate"],m["channels"]
                if rate not in (22050,44100,48000) or ch not in (1,2) or not 20<=m["duration_metadata_seconds"]<=360:
                    failures.append(dict(ordinal=n,status="UNSUPPORTED_METADATA_GEOMETRY"));continue
                clocks+=1
                try:native=NativeClock(path,h,duration="long-360",keep_pcm=False)
                except Reject as ex:
                    if ex.code not in ("DECODER_FAILED","DECODE_OUTPUT_EXCEEDS_BOUND"):raise
                    failures.append(dict(ordinal=n,status=ex.code));continue
                except ValueError as ex:
                    if batch_id!="e07" or str(ex)!="native clock probe errors":raise
                    failures.append(dict(ordinal=n,status="NATIVE_CLOCK_PROBE_ERRORS"));continue
                clock={k:native.timeline[k] for k in ("sample_rate_hz","frame_count","source_channels")}
                c.need((clock["sample_rate_hz"],clock["source_channels"])==(rate,ch),"B4 native metadata drift")
                if not 20*rate<=clock["frame_count"]<=360*rate or clock["frame_count"]*ch*4>128*MIB:
                    failures.append(dict(ordinal=n,status="UNSUPPORTED_NATIVE_GEOMETRY"));continue
                budget=bc.clock_budget(clock["frame_count"],rate,ch)
                costs={stage:dict(wall_seconds=sec,host_bytes=4*1024**3,gpu_bytes=0,output_bytes=budget[key],provider_calls=0) for stage,sec,key in (("prepare",100,"prepare_output_bytes"),("mix_cpu",120,"mix_output_bytes"))}
                source=intent.source_identity(path,h,"r82-"+batch_id+"-"+str(n),{})
                c.need(source["bytes"]==r["bytes"],"source size")
                authority=dict(format="audio-kg-r82-"+batch_id+"-engineering-wave/1",head=head,source=source,clock=clock,ordinal=n,admission_sha256=pin,partition_candidate_sha256=PART,scope="ENGINEERING_FEEDBACK_ONLY",native_receipt_sha256=i.digest(i.canonical(native.receipt)),acceptedClaims=0)
                if extension:authority.update(membership_sha256=membership_pin,batch=batch_id.upper())
                rows.append(dict(path=path,source=source,clock=clock,costs=costs,authority=authority));valid.append(n)
                clock_receipts.append(dict(ordinal=n,receipt=native.receipt))
                if batch_id=="e07":i.write_private(wave/("clock-%02d.private.json"%n),clock_receipts[-1])
            cp=i.write_private(wave/"native-clocks.private.json",clock_receipts)
            if not rows:
                results.append(dict(start=start,valid=[],clock_sha256=cp,actual_calls=0,candidate_calls=0));continue
            native_output+=sum(v["output_bytes"] for r in rows for v in r["costs"].values());native_wall+=220*len(rows)
            c.need(clocks<=a["clock_calls"] and native_output<=a["native_output_cap"] and native_wall<=a["native_wall_cap"],"B4 aggregate reservation")
            def auth(r):return r in rows and i.digest(raw)==pin and sap.file_sha(r["path"])==r["source"]["content_sha256"]
            assets={"tools/music-analysis/research/v02_b4_engineering.py":c.file_sha(P(common.__file__))}
            if extension:
                for p in (worker_path,P(common.__file__).with_name("v02_batch3_tools.py"),P(common.__file__).with_name("v02_r4_gap_policy.py")):assets["tools/music-analysis/research/"+p.name]=c.file_sha(p)
            if batch_id in ("e02","e03","e04","e05","e06","e07"):
                for p in (P(common.__file__).with_name("r6_pitch_pair.py"),P(common.__file__).with_name("v02_e02_proposal.py")):assets["tools/music-analysis/research/"+p.name]=c.file_sha(p)
            if batch_id in ("e03","e04","e05","e06","e07"):
                for p in (P(common.__file__).with_name("r7_novelty.py"),P(common.__file__).with_name("v02_e03_proposal.py"),P(common.__file__).with_name("v02_e03_whole.py")):assets["tools/music-analysis/research/"+p.name]=c.file_sha(p)
            if batch_id in ("e04","e05","e06","e07"):
                for p in (P(common.__file__).with_name("r8_production_pair.py"),P(common.__file__).with_name("v02_e04_proposal.py")):assets["tools/music-analysis/research/"+p.name]=c.file_sha(p)
            if batch_id in ("e05","e06","e07"):
                for p in (P(common.__file__).with_name("r9_tonal_pair.py"),P(common.__file__).with_name("v02_e05_proposal.py")):assets["tools/music-analysis/research/"+p.name]=c.file_sha(p)
            if batch_id in ("e06","e07"):
                for p in (P(common.__file__).with_name("r10_timbre_pair.py"),P(common.__file__).with_name("v02_e06_proposal.py")):assets["tools/music-analysis/research/"+p.name]=c.file_sha(p)
            if batch_id=="e07":
                for p in (P(common.__file__).with_name("v02_e07_proposal.py"),P(common.__file__).with_name("v02_r1_retained.py")):assets["tools/music-analysis/research/"+p.name]=c.file_sha(p)
            kw=dict(geometry_profile=profile,authorize=auth,arm_ref="R82-"+batch_id+"-engineering-"+str(start),result_scope=scope,slots=1,output_capacity=max(v["output_bytes"] for r in rows for v in r["costs"].values()),extra_assets=assets)
            with tempfile.TemporaryDirectory(dir=w) as t:plan=batch.run_batch(w,head,ev,P(t),rows,freeze_only=True,**kw)
            fp=i.write_private(wave/"plan.private.json",plan)
            tick=time.monotonic()
            with (wave/"native-run.private.log").open("x") as log, contextlib.redirect_stdout(log):
                result=batch.run_batch(w,head,ev,wave,rows,**kw)
            elapsed=time.monotonic()-tick
            c.need(result["actual_calls"]==2*len(valid) and [r["source_sha256"] for r in result["rows"]]==[selected[n-start] for n in valid],"B4 actual native membership")
            bp=sap.file_sha(wave/"batch-result.json");target=wave/"candidate-tools";target.mkdir(mode=0o700)
            tasks=[(n,0) for n in valid]+([(start,1),(start,2)] if start in valid else [])
            cand=[];stats=[]
            for n,k in tasks:
                candidate_calls+=1;c.need(candidate_calls<=a["candidate_calls"],"B4 candidate budget")
                o=run_json([sys.executable,str(worker_path.resolve()),"worker",str(w),str(wave),bp,str(n),str(k),str(start),pin,head],cwd=P(__file__).resolve().parents[3],env=dict(os.environ,CUDA_VISIBLE_DEVICES="",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1"),limits=Limits(120 if batch_id in ("e03","e04","e05","e06","e07") else 80,4*1024**3,262144,262144))
                i.write_private(target/("attempt-%02d-%d.json"%(n,k)),o);c.need(o["status"]=="DONE","B4 candidate worker")
                q=o["payload"];c.need(q["ordinal"]==n and q["section"]==k and q["source_sha256"]==selected[n-start] and q["baseline_exact"]==(k==0) and q["native_decodes"]==q["resample_calls"]==q["acceptedClaims"]==0,"B4 candidate lineage")
                if extension:
                    gate=q["conditional_gap"];c.need(gate["conditional_hpss_calls"]+gate["audit_only_hpss_calls"]==1,"one HPSS per audit interval")
                cand.append(dict(result=q,observed={k:o[k] for k in ("wall_seconds","wait4_peak_rss_bytes","stdout_bytes_observed","stderr_bytes_observed")}))
                stats.append(dict(ordinal=n,section=k,coverage=q["coverage"],adaptive=q["adaptive"],seconds=q["seconds"],wall_seconds=o["wall_seconds"],peak_rss=o["wait4_peak_rss_bytes"]))
            cp2=i.write_private(target/"result.private.json",dict(format="audio-kg-r82-"+batch_id+"-candidate/1",head=head,batch_sha256=bp,rows=cand,independent_accuracy="NOT_ASSESSED",acceptedClaims=0))
            if extension:
                for zrow,item in zip(stats,cand):
                    q=item["result"];zrow["conditional_gap"]={k:v for k,v in q["conditional_gap"].items() if k!="rows"};zrow["rhythm_observations"]=dict(beat_events=len(q["rhythm"]["beats"]),periodicity_candidates=len(q["rhythm"]["periodicity"]))
            if batch_id in ("e02","e03","e04","e05","e06","e07"):
                for zr,item in zip(stats,cand):
                    v=item["result"]["pitch"];zr["pitch_summary"]=v["summary"];zr["pitch_seconds"]=v["seconds"]
            if batch_id in ("e03","e04","e05","e06","e07"):
                for zr,item in zip(stats,cand):
                    q=item["result"];c.need(("whole" in q)==(q["section"]==0),"whole per valid source")
                    if "whole" in q:zr["whole_summary"]=q["whole"]["summary"];zr["whole_seconds"]=q["whole"]["seconds"]
            if batch_id in ("e04","e05","e06","e07"):
                for zr,item in zip(stats,cand):
                    q=item["result"];c.need(("production" in q)==(q["section"]==0),"production per valid source")
                    if "production" in q:zr["production_summary"]=q["production"]["summary"];zr["production_seconds"]=q["production"]["seconds"]
            if batch_id in ("e05","e06","e07"):
                for zr,item in zip(stats,cand):
                    q=item["result"];c.need(("tonal" in q)==(q["section"]==0),"tonal per source")
                    if "tonal" in q:zr["tonal_summary"]=q["tonal"]["routes"]
            if batch_id in ("e06","e07"):
                for zr,item in zip(stats,cand):
                    q=item["result"];c.need(("timbre" in q)==(q["section"]==0),"timbre per source")
                    if "timbre" in q:zr["timbre_summary"]=q["timbre"]["summary"];zr["timbre_seconds"]=q["timbre"]["seconds"]
            summary=dict(start=start,valid=valid,clock_sha256=cp,plan_sha256=fp,batch_sha256=bp,candidate_sha256=cp2,actual_calls=result["actual_calls"],candidate_calls=len(cand),elapsed_seconds=elapsed,stats=stats)
            i.write_private(wave/"summary.private.json",summary);results.append(summary)
            print(batch_id.upper()+"_WAVE_DONE",start,len(valid),len(cand),flush=True)
        c.need(sum(len(x["valid"]) for x in results)+len(failures)==20,"B4 terminal denominator")
        obj=dict(format="audio-kg-r82-"+batch_id+"-engineering/1",head=head,partition_sha256=PART,admission_sha256=pin,scope="ENGINEERING_FEEDBACK_ONLY",planned=20,waves=results,failures=failures,clock_calls=clocks,native_calls=sum(x["actual_calls"] for x in results),candidate_calls=candidate_calls,native_output_reserved=native_output,native_wall_reserved=native_wall,independent_accuracy="NOT_ASSESSED",final_access=0,acceptedClaims=0)
        if extension:obj.update(batch=batch_id.upper(),membership_sha256=membership_pin,original100_unchanged=True)
        obj.update(recovery=dict(controller_head=recovery_head,interrupted_job="job_01M9ACEYMJ00S63QPKDGE92TQB",prefix_readback_job="job_01M9AEF0Y900SBJANBRFYJPQBJ",reused_ordinals=list(range(1,13)),new_ordinals=list(range(13,21)),reused_candidate_calls=18,source_head=head))
        h=i.write_private(dest/"result.private.json",obj);print(batch_id.upper()+"_RESULT "+json.dumps(dict(result_sha256=h,**obj),sort_keys=True),flush=True)
if __name__=="__main__":
    w,ev,dest,feedback_dest=map(P,sys.argv[1:5]);rh=sys.argv[5]
    c.need(not feedback_dest.exists() and sap.pin(SNAP["admission"]),"fresh consumer")
    raw=(ev/"controller-admission.json").read_bytes();pin=i.digest(raw);a=engine.admission(raw,SOURCE_HEAD,pin)
    resume_members(w,ev,dest,SOURCE_HEAD,raw,pin,a,engine.membership(w),profile="R82_E07_ENGINEERING",membership_pin=engine.PIN,worker_path=P(engine.__file__),recovery_head=rh)
    source_pin=i.digest((dest/"result.private.json").read_bytes())
    consumer.run(w,dest,feedback_dest,source_pin,SOURCE_HEAD)
    readback.readback(dest,feedback_dest,source_pin,SOURCE_HEAD,"E07")
