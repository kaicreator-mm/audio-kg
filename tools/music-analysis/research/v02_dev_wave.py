"""R8.2 bounded development wave executor: reuse P09; no heldout access."""
import pathlib,json,sys,tempfile,os,fcntl,shutil,time
import sap
import sap_v2_contract as c
import pipeline_v2_intent as intent
import p09_native_batch_control as batch
import v02_local_intake as i
import v02_exposure_control as e
import v02_b0_clock as bc
import v02_reference_protocol as ref
import v02_canary_plan as canary
from source_clock import NativeClock
P=pathlib.Path
MAX_OUTPUT=8*207*1024**2
MAX_WALL=1760
def select(part,ordinals,prior):
    c.need(ordinals in ([5,6,7,8],[9,10,11,12],[13,14,15,16],[17,18,19,20],[21,22,23,24],[25,26,27,28],[29,30,31,32],[33,34,35,36],[37,38,39,40],[41,42,43,44],[45,46,47,48],[49,50,51,52],[53,54,55,56],[57,58,59,60]),"bounded wave ordinals")
    dev=part["dev"];held=part["iteration_candidate"]+part["locked_final_candidate"]
    c.need(len(dev)==60 and len(set(dev+held))==100 and not set(dev)&set(held),"candidate partition")
    selected=[dev[n-1] for n in ordinals]
    c.need(not set(selected)&set(prior) and not set(selected)&set(held),"prior or heldout exposure")
    return selected
def run(w,head,ev,dest,admission,verify):
    c.need(callable(verify) and verify(admission) is True,"current controller admission")
    a=json.loads(admission)
    scopes={"ADMIT_DEV_5_12_CPU_ONLY":(5,13),"ADMIT_DEV_13_20_CPU_ONLY":(13,21),"ADMIT_DEV_21_24_PAIRED_TOOLS":(21,25),"ADMIT_DEV_25_40_PAIRED_TOOLS":(25,41),"ADMIT_DEV_41_60_ENHANCED_TOOLS":(41,61),"ADMIT_DEV_45_60_RESUME":(45,61)}
    c.need(a["decision"] in scopes,"development wave scope")
    lo,hi=scopes[a["decision"]]
    c.need(a["head"]==head and a["ordinals"]==list(range(lo,hi)) and a["max_attempts_per_stage"]==1 and a["stage_output_cap"]==((hi-lo)*207*1024**2) and a["stage_wall_cap"]==((hi-lo)*220) and a["gpu_calls"]==a["provider_calls"]==a["asr_calls"]==0,"wave admission scope")
    c.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh dev run")
    z=e.load_pinned(w/"v02-b0-intake-244-b09fc6d2/intake.private.json",e.PIN)
    p=e.load_pinned(w/"v02-b0-clock-244-951b6e2f/partition-candidate.private.json",canary.PART)
    prior=e.load_pinned(w/"v02-b1-canary-244-e740c2fe/batch-result.json","ee2c57990810496cf26d1c0cbff96b5e4af64944aa5e971d49503e4cee4653ef")
    done=[x["source_sha256"] for x in prior["rows"]];c.need(done==p["dev"][:4],"previous canary order")
    if lo>=13:
        prev=e.load_pinned(w/"v02-b1-dev-5-12-244-4a9d3bf0/result.private.json","869daa8a633b2a0e582df5bf503a46f2d00a26b06518997d7412685fedfcb4c8")
        for wave in prev["waves"]:
            done.extend(x["source_sha256"] for x in wave["rows"])
        c.need(done==p["dev"][:12],"previous twelve exact actual order")
    if lo>=21:
        prev=e.load_pinned(w/"v02-b1-dev-13-20-244-330beeac/result.private.json","2eb66cd9f3faecf1113552d0b83feae0a91dd53e8aa32bb081e91f0120e81377")
        for wave in prev["waves"]:
            done.extend(x["source_sha256"] for x in wave["rows"])
        c.need(done==p["dev"][:20],"previous twenty exact actual order")
        calls=6*((hi-lo)//4)-(2 if lo==45 else 0)
        c.need(a.get("candidate_calls")==calls and a.get("candidate_wall_cap")==80*calls and a.get("candidate_output_cap")==262144*calls,"second batch candidate admission")
    if lo>=25:
        prev=e.load_pinned(w/"v02-b2-dev-21-24-244-4f2670be/result.private.json","8ea90698a863834248e7765ba73bf3fe62d4104e1a32c7e4e93017f6ba856a12")
        c.need(len(prev["waves"])==1 and prev["waves"][0]["candidate"]["calls"]==6,"previous paired execution")
        done.extend(x["source_sha256"] for x in prev["waves"][0]["rows"])
        c.need(done==p["dev"][:24],"previous twenty-four exact actual order")
    if lo>=41:
        prev=e.load_pinned(w/"v02-b2-dev-25-40-244-5d23861b/result.private.json","3f63620d545b59e6a65c35068a13957d97e3e5d70cc45dc1e6edb676760dd8f5")
        c.need(len(prev["waves"])==4 and all(x["candidate"]["calls"]==6 for x in prev["waves"]),"prior B2 full candidate evidence")
        for wave in prev["waves"]:done.extend(x["source_sha256"] for x in wave["rows"])
        c.need(done==p["dev"][:40],"previous forty exact actual order")
        r2=e.load_pinned(w/"v02-r2-hpss-244-c10398aa/result.private.json","92e3ecbf9b0f8997cb376d9fb120f207f04e9d6b60f36ea987a6b059b52e8ccf")
        c.need(len(r2["rows"])==6 and r2["acceptedClaims"]==0,"R2 actual intervention evidence")
    exclusions=[]
    if lo==45:
        d=w/"v02-b3-dev-41-60-244-0ca321d4/wave-41"
        prev=e.load_pinned(d/"paired-summary.private.json","fc5bc6de7b037bce4e10f7b9c2850e83135ccb8d6d6a0b0b13d2b06a29806d50")
        c.need(prev["candidate"]["calls"]==6 and prev["batch_sha256"]=="35425f3b705d56a13722256eca0d422938b322e68d58e9308faf5057ebe57170" and prev["candidate"]["result_sha256"]=="228b2fa2a6240496a706a2c863a20ff78a8b023b68be194d628d93dfd1a82473","prior B3 wave")
        e.load_pinned(d/"batch-result.json",prev["batch_sha256"]);e.load_pinned(d/"candidate-tools/result.private.json",prev["candidate"]["result_sha256"])
        done.extend(x["source_sha256"] for x in prev["rows"])
        c.need(done==p["dev"][:44] and a.get("known_decode_failures")==[46,47],"resume exact exclusions")
        exclusions=[dict(ordinal=n,source_sha256=p["dev"][n-1],status="FAILED_STRICT_DECODE",evidence_job="job_01M98JETHC00HD4CRFA8W2WTSG",reason="DECODER_FAILED_INVALID_DATA",acceptedClaims=0) for n in (46,47)]
    by={r["source_sha256"]:r for r in e.source_rows(z)};root=P(z["root"]);c.need(root==P("/mnt/e/Music/MM"),"authorized root")
    cfg=sap.read_json(w/"config-7f8ca05.json");lock=P(cfg["locks"]["akg_manual"])
    c.need(lock.is_file() and not lock.is_symlink(),"manual lock")
    with lock.open("rb") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        mem=int(next(x.split()[1] for x in P("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")))*1024
        disk=shutil.disk_usage(w).free
        c.need(mem>=6*1024**3 and disk>=12*1024**3,"resources")
        dest.mkdir(mode=0o700);ap=i.write_private(dest/"admission.private.json",dict(controller=a,ram=mem,disk=disk))
        results=[];total_output=0;total_wall=0
        if exclusions:i.write_private(dest/"failed-sources.private.json",exclusions)
        for start in range(lo,hi,4):
            ords=list(range(start,start+4));selected=select(p,ords,done)
            if lo==45 and start==45:
                ords=[45,48];selected=[p["dev"][n-1] for n in ords]
            rows=[];cards=[];clocks=[]
            for n,h in zip(ords,selected):
                r=by[h];path=root/r["path"];m=r["metadata"]
                expected=(22050,2) if n==41 else (44100,1) if n==51 else (48000,2) if n in (23,26,33,40,53,55,13,19) and m["rate"]==48000 else (44100,2)
                if n in (53,55):expected=(48000,2)
                c.need(path.resolve().is_relative_to(root.resolve()) and not path.is_symlink() and list(i.stamp(path))==r["stamp"] and (m["rate"],m["channels"])==expected and 20<=m["duration_metadata_seconds"]<=360,"bounded dev geometry")
                native=NativeClock(path,h,duration="long-360",keep_pcm=False)
                clock={k:native.timeline[k] for k in ("sample_rate_hz","frame_count","source_channels")}
                rate=clock["sample_rate_hz"]
                c.need(rate==m["rate"] and clock["source_channels"]==expected[1] and 20*rate<=clock["frame_count"]<=360*rate,"actual dev clock")
                b=bc.clock_budget(clock["frame_count"],rate,expected[1])
                costs={stage:dict(wall_seconds=sec,host_bytes=b["host_bytes_per_stage"],gpu_bytes=0,output_bytes=b[key],provider_calls=0) for stage,sec,key in (("prepare",100,"prepare_output_bytes"),("mix_cpu",120,"mix_output_bytes"))}
                source=intent.source_identity(path,h,"r82-dev-"+str(n),{})
                c.need(source["bytes"]==r["bytes"],"actual source size")
                authority=dict(format="audio-kg-r82-development-wave/1",head=head,source=source,clock=clock,ordinal=n,claim_comment=7483385214,admission_sha256=ap,partition_candidate_sha256=canary.PART,native_receipt_sha256=i.digest(i.canonical(native.receipt)),acceptedClaims=0)
                rows.append(dict(path=path,source=source,clock=clock,costs=costs,authority=authority))
                N=clock["frame_count"];L=20*rate;cards.append(dict(ordinal=n,source_sha256=h,hint_group=p["group_ids"][h],clock=clock,intervals=[[0,L],[(N-L)//2,(N-L)//2+L],[N-L,N]],baseline_evaluated_scope=[0,L],independent_reference="MISSING",accuracy="NOT_ASSESSED"))
                clocks.append(dict(ordinal=n,source_sha256=h,receipt=native.receipt))
            total_output+=sum(v["output_bytes"] for r in rows for v in r["costs"].values());total_wall+=sum(v["wall_seconds"] for r in rows for v in r["costs"].values())
            c.need(total_output<=a["stage_output_cap"] and total_wall<=a["stage_wall_cap"],"aggregate reservation")
            wave=dest/("wave-"+str(start));wave.mkdir(mode=0o700)
            cp=i.write_private(wave/"reference-scope.private.json",dict(protocol=ref.cards(),cards=cards,partition_candidate_sha256=canary.PART,acceptedClaims=0))
            np=i.write_private(wave/"native-clocks.private.json",clocks)
            def auth(r):return r in rows and verify(admission) is True and sap.file_sha(r["path"])==r["source"]["content_sha256"]
            kw=dict(geometry_profile="R82_DEV_41_60" if lo>=41 else ("R82_DEV_25_40" if lo==25 else ("R82_DEV_21_24" if lo==21 else ("R82_DEV_13_20" if lo==13 else "R81_STEREO"))),authorize=auth,arm_ref="R82-dev-wave-"+str(start),result_scope="R82_DEV_FIXED_BASELINE_ACTUAL",slots=1,output_capacity=max(v["output_bytes"] for r in rows for v in r["costs"].values()),extra_assets={"tools/music-analysis/research/v02_dev_wave.py":c.file_sha(P(__file__))})
            with tempfile.TemporaryDirectory(dir=w) as t:plan=batch.run_batch(w,head,ev,P(t),rows,freeze_only=True,**kw)
            fp=i.write_private(wave/"plan.private.json",plan)
            print("WAVE_ADMITTED",start,fp,cp,np,flush=True)
            tick=time.monotonic()
            result=batch.run_batch(w,head,ev,wave,rows,**kw)
            elapsed=time.monotonic()-tick
            c.need(result["actual_calls"]==2*len(ords) and len(result["rows"])==len(ords) and [x["source_sha256"] for x in result["rows"]]==selected,"wave result")
            done+=selected
            summary=dict(ordinals=ords,batch_sha256=sap.file_sha(wave/"batch-result.json"),plan_sha256=fp,reference_scope_sha256=cp,native_clock_sha256=np,elapsed=elapsed,rows=result["rows"])
            results.append(summary);i.write_private(wave/"summary.private.json",summary)
            if lo>=41:
                import v02_batch3_tools
                summary["candidate"]=v02_batch3_tools.run(w,wave,summary["batch_sha256"],head,start)
                i.write_private(wave/"paired-summary.private.json",summary)
            elif lo>=21:
                import v02_batch2_tools
                summary["candidate"]=v02_batch2_tools.run(w,wave,summary["batch_sha256"],head,start)
                i.write_private(wave/"paired-summary.private.json",summary)
            print("WAVE_DONE",start,"elapsed",elapsed,flush=True)
        obj=dict(format="audio-kg-r82-dev-waves/1",head=head,admission_sha256=ap,waves=results,stage_output_reserved=total_output,stage_wall_reserved=total_wall,heldout_decodes=0,acceptedClaims=0)
        if exclusions:obj["failed_sources"]=exclusions
        pin=i.write_private(dest/"result.private.json",obj);print("R82_WAVES",json.dumps(dict(result_sha256=pin,**obj),sort_keys=True),flush=True)
if __name__=="__main__":
    w,ev,dest=map(P,sys.argv[1:4]);head=sys.argv[4];raw=(ev/"controller-admission.json").read_bytes()
    # The gateway relay authenticated the exact live controller comment
    # immediately before forwarding this immutable archive.
    expected=sys.argv[5]
    run(w,head,ev,dest,raw,lambda b:i.digest(b)==expected)
