"""Owner-approved B4 engineering batch, fixed original 20, not independent validation."""
import pathlib,json,sys,os,fcntl,shutil,time,tempfile,contextlib,unittest
import sap
import sap_v2_contract as c
import pipeline_v2_intent as intent
import p09_native_batch_control as batch
import v02_local_intake as i
import v02_exposure_control as e
import v02_b0_clock as bc
import v02_r1_retained as retained
import v02_batch3_tools as tools
import v02_batch3_feedback as feedback
from source_clock import NativeClock
from shared_pipeline.contracts import Reject
from song_assets.pipeline_v2_local_process import Limits,run_json
P=pathlib.Path
PART="ac225b689df822f5cb5a63c2ebdab9953f6c185dcad919d6d5b7a4502d21ba68"
STARTS=(61,65,69,73,77)
MIB=1024**2
def select(part,ordinals):
    dev=part["dev"];it=part["iteration_candidate"];final=part["locked_final_candidate"]
    c.need(len(dev)==60 and len(it)==len(final)==20 and len(set(dev+it+final))==100,"fixed partition")
    c.need(ordinals in [list(range(s,s+4)) for s in STARTS],"B4 exact wave")
    chosen=[it[n-61] for n in ordinals]
    c.need(not set(chosen)&set(dev+final),"B4 source isolation")
    return chosen
def admission(raw,head,pin):
    c.need(i.digest(raw)==pin,"admission pin")
    a=json.loads(raw)
    c.need(a==dict(decision="ADMIT_B4_ENGINEERING_FEEDBACK",head=head,owner_comment=7491393060,partition_sha256=PART,ordinals=list(range(61,81)),scope="ENGINEERING_FEEDBACK_ONLY",native_calls=40,native_wall_cap=4400,native_output_cap=20*207*MIB,clock_calls=20,clock_timeout_cap=3000,candidate_calls=30,candidate_wall_cap=2400,candidate_output_cap=30*262144,gpu_calls=0,provider_calls=0,asr_calls=0,acceptedClaims=0),"exact B4 admission")
    return a
def worker(w,d,bpin,n,k,start,apin,head):
    raw=(d.parent/"controller-admission.json").read_bytes();admission(raw,head,apin)
    part=e.load_pinned(w/"v02-b0-clock-244-951b6e2f/partition-candidate.private.json",PART)
    ords=list(range(start,start+4));selected=select(part,ords)
    c.need(n in ords and k in (0,1,2) and (k==0 or n==start) and d.name=="wave-"+str(start),"B4 candidate task")
    native=e.load_pinned(d/"batch-result.json",bpin);h=selected[ords.index(n)]
    c.need(native["scope"]=="R82_B4_ENGINEERING_BASELINE_ACTUAL" and all(r["source_sha256"] in selected for r in native["rows"]),"B4 retained receipt scope")
    return tools.observe_retained(n,k,*retained.load_member(w,k,d,native,h))
def run(w,ev,dest,head,raw,pin):
    a=admission(raw,head,pin)
    part=e.load_pinned(w/"v02-b0-clock-244-951b6e2f/partition-candidate.private.json",PART)
    return run_members(w,ev,dest,head,raw,pin,a,part["iteration_candidate"],profile="R82_B4_ENGINEERING",membership_pin=PART,worker_path=P(__file__))

def run_members(w,ev,dest,head,raw,pin,a,selected_all,*,profile,membership_pin,worker_path):
    """Common stage-major engineering execution; wrappers authenticate exact membership."""
    c.need(profile in ("R82_B4_ENGINEERING","R82_E01_ENGINEERING","R82_E02_ENGINEERING","R82_E03_ENGINEERING","R82_E04_ENGINEERING","R82_E05_ENGINEERING","R82_E06_ENGINEERING","R82_E07_ENGINEERING") and len(selected_all)==len(set(selected_all))==20,"explicit engineering scope")
    extension=profile!="R82_B4_ENGINEERING"
    starts=(1,5,9,13,17) if extension else STARTS
    first=starts[0];batch_id={"R82_B4_ENGINEERING":"b4","R82_E01_ENGINEERING":"e01","R82_E02_ENGINEERING":"e02","R82_E03_ENGINEERING":"e03","R82_E04_ENGINEERING":"e04","R82_E05_ENGINEERING":"e05","R82_E06_ENGINEERING":"e06","R82_E07_ENGINEERING":"e07"}[profile]
    scope="R82_"+batch_id.upper()+"_ENGINEERING_BASELINE_ACTUAL"
    c.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh engineering output")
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
        dest.mkdir(mode=0o700);(dest/"controller-admission.json").write_bytes(raw);(dest/"controller-admission.json").chmod(0o600)
        results=[];failures=[];native_output=0;native_wall=0;candidate_calls=0;clocks=0
        for start in starts:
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
            assets={"tools/music-analysis/research/v02_b4_engineering.py":c.file_sha(P(__file__))}
            if extension:
                for p in (worker_path,P(__file__).with_name("v02_batch3_tools.py"),P(__file__).with_name("v02_r4_gap_policy.py")):assets["tools/music-analysis/research/"+p.name]=c.file_sha(p)
            if batch_id in ("e02","e03","e04","e05","e06","e07"):
                for p in (P(__file__).with_name("r6_pitch_pair.py"),P(__file__).with_name("v02_e02_proposal.py")):assets["tools/music-analysis/research/"+p.name]=c.file_sha(p)
            if batch_id in ("e03","e04","e05","e06","e07"):
                for p in (P(__file__).with_name("r7_novelty.py"),P(__file__).with_name("v02_e03_proposal.py"),P(__file__).with_name("v02_e03_whole.py")):assets["tools/music-analysis/research/"+p.name]=c.file_sha(p)
            if batch_id in ("e04","e05","e06","e07"):
                for p in (P(__file__).with_name("r8_production_pair.py"),P(__file__).with_name("v02_e04_proposal.py")):assets["tools/music-analysis/research/"+p.name]=c.file_sha(p)
            if batch_id in ("e05","e06","e07"):
                for p in (P(__file__).with_name("r9_tonal_pair.py"),P(__file__).with_name("v02_e05_proposal.py")):assets["tools/music-analysis/research/"+p.name]=c.file_sha(p)
            if batch_id in ("e06","e07"):
                for p in (P(__file__).with_name("r10_timbre_pair.py"),P(__file__).with_name("v02_e06_proposal.py")):assets["tools/music-analysis/research/"+p.name]=c.file_sha(p)
            if batch_id=="e07":
                for p in (P(__file__).with_name("v02_e07_proposal.py"),P(__file__).with_name("v02_r1_retained.py")):assets["tools/music-analysis/research/"+p.name]=c.file_sha(p)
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
        h=i.write_private(dest/"result.private.json",obj);print(batch_id.upper()+"_RESULT "+json.dumps(dict(result_sha256=h,**obj),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_partition(self):
        p=dict(dev=list(range(60)),iteration_candidate=list(range(60,80)),locked_final_candidate=list(range(80,100)))
        self.assertEqual(select(p,[61,62,63,64]),[60,61,62,63])
        with self.assertRaises(ValueError):select(p,[81,82,83,84])
        p["iteration_candidate"][0]=80
        with self.assertRaises(ValueError):select(p,[61,62,63,64])
    def test_geometry(self):
        clock=dict(sample_rate_hz=48000,frame_count=48000*180,source_channels=2)
        a=dict(format="audio-kg-r82-b4-engineering-wave/1",clock=clock,ordinal=61,partition_candidate_sha256=PART,scope="ENGINEERING_FEEDBACK_ONLY",acceptedClaims=0)
        batch.batch_clock_gate(clock,geometry_profile="R82_B4_ENGINEERING",authority=a)
        with self.assertRaises(ValueError):batch.batch_clock_gate(clock,geometry_profile="R82_B4_ENGINEERING",authority=dict(a,ordinal=81))
        with self.assertRaises(ValueError):batch.batch_clock_gate(clock,geometry_profile="R82_B4_ENGINEERING",authority=dict(a,scope="FINAL"))
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    elif sys.argv[1]=="worker":print(json.dumps(worker(P(sys.argv[2]),P(sys.argv[3]),sys.argv[4],int(sys.argv[5]),int(sys.argv[6]),int(sys.argv[7]),sys.argv[8],sys.argv[9]),sort_keys=True,allow_nan=False))
    else:
        w,ev,dest=map(P,sys.argv[1:4]);run(w,ev,dest,sys.argv[4],(ev/"controller-admission.json").read_bytes(),sys.argv[5])
