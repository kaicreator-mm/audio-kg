"""R8.2 first-four development canary planning; no execution entry point.

Use actual private clock/loader receipts and existing P09 native batch freeze.
The work-group partition and concrete reference cards must be admitted before
any runtime, and an authenticated exact run admission is still required.
"""
import json,pathlib,sys,tempfile
import sap
import sap_v2_contract as c
import pipeline_v2_intent as intent
import p09_native_batch_control as batch
import v02_b0_clock as bc
import v02_exposure_control as e
import v02_local_intake as i
P=pathlib.Path
CLOCK="32754b65ab036bb038ef757aeec1cc83d7bfc7ca60f24525ea5d5b8453213d5d"
PART="ac225b689df822f5cb5a63c2ebdab9953f6c185dcad919d6d5b7a4502d21ba68"
LOADER="4504ee2cd88ed4a829b7fb1bdf97dbeee599426d6710d59f766ba237f1a0cb00"
def rows(w,head):
    z=e.load_pinned(w/"v02-b0-intake-244-b09fc6d2/intake.private.json",e.PIN)
    p=e.load_pinned(w/"v02-b0-clock-244-951b6e2f/partition-candidate.private.json",PART)
    q=e.load_pinned(w/"v02-b0-clock-244-951b6e2f/clock-preflight.private.json",CLOCK)
    a=e.load_pinned(w/"v02-b0-native-loader-244-4c8c37bb/loader.private.json",LOADER)
    c.need(q["partition_sha256"]==PART and a["prior_clock_sha256"]==CLOCK and len(a["rows"])==len(q["outcomes"])==4,"R82 exact four")
    c.need([x["source_sha256"] for x in a["rows"]]==[x["source_sha256"] for x in q["outcomes"]]==p["dev"][:4],"R82 canary membership")
    by={r["source_sha256"]:r for r in e.source_rows(z)};root=P(z["root"])
    c.need(root==P("/mnt/e/Music/MM"),"R82 authorized local root")
    out=[]
    for n,(x,y) in enumerate(zip(q["outcomes"],a["rows"]),1):
        h=x["source_sha256"];clock=x["clock"];r=by[h];path=root/r["path"]
        c.need(path.resolve().is_relative_to(root.resolve()) and not path.is_symlink() and list(i.stamp(path))==r["stamp"] and x["status"]=="DONE" and clock==y["clock"],"R82 canary source clock")
        source=intent.source_identity(path,h,"r82-dev-"+str(n),{})
        c.need(source["bytes"]==r["bytes"],"R82 source bytes")
        b=bc.clock_budget(clock["frame_count"],clock["sample_rate_hz"],clock["source_channels"])
        c.need(b==x["prospective_budget"],"R82 budget drift")
        costs={stage:dict(wall_seconds=sec,host_bytes=b["host_bytes_per_stage"],gpu_bytes=0,output_bytes=b[key],provider_calls=0) for stage,sec,key in (("prepare",100,"prepare_output_bytes"),("mix_cpu",120,"mix_output_bytes"))}
        authority=dict(format="audio-kg-r82-dev-canary-scope/1",source=source,clock=clock,head=head,ordinal=n,claim_comment=7483385214,partition_candidate_sha256=PART,clock_preflight_sha256=CLOCK,loader_receipt_sha256=LOADER,scope="DEVELOPMENT_ONLY_PLAN_NO_RUNTIME_ADMISSION",acceptedClaims=0)
        out.append(dict(path=path,source=source,clock=clock,costs=costs,authority=authority))
    return out
def freeze(w,head,evdir,root):
    r=rows(w,head)
    return batch.run_batch(w,head,evdir,root,r,authorize=lambda x:x in r and c.file_sha(x["path"])==x["source"]["content_sha256"],arm_ref="R82-dev-first-four-v1",result_scope="R82_DEV_CANARY_PLAN_ONLY",slots=1,output_capacity=max(v["output_bytes"] for x in r for v in x["costs"].values()),freeze_only=True,geometry_profile="R82_DEV_CANARY",extra_assets={"tools/music-analysis/research/v02_canary_plan.py":c.file_sha(P(__file__)),"tools/music-analysis/research/v02_b0_clock.py":c.file_sha(P(bc.__file__))})
def main(w,head,evdir,dest):
    c.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh canary freeze")
    dest.mkdir(mode=0o700);p=freeze(w,head,evdir,dest)
    raw=sap.canonical(p);h=i.write_private(dest/"canary-plan.private.json",p)
    c.need(h==sap.digest(raw) and not (dest/"unified.sqlite").exists(),"freeze only")
    with tempfile.TemporaryDirectory(dir=w) as tmp:c.need(freeze(w,head,evdir,P(tmp))==p,"repeat exact plan")
    print("R82_CANARY_PLAN",json.dumps(dict(plan_sha256=h,arms=len(p["arms"]),children=sum(len(x["children"]) for x in p["arms"]),head=head,binding=p["binding_sha256"],matched=p["matched_receipt_sha256"],ledger_created=False,cohort="NOT_FROZEN",runtime="NOT_ADMITTED",acceptedClaims=0),sort_keys=True),flush=True)
if __name__=="__main__":
    main(P(sys.argv[1]),sys.argv[2],P(sys.argv[3]),P(sys.argv[4]))
