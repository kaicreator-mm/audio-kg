"""Fixed E08 demand scan and new-source bounded CPU pilot; no external return."""
import argparse, collections, hashlib, json, os, pathlib, resource, shutil, subprocess, tempfile, time
import numpy as np
from v02_r31_professional_consumer import demand,consume
from v02_r3_vocal_sidecar import canonical,sha,need,parse
from v02_r3_vocal_overlay import compile_overlay,PARENT_FILES
from music_algorithms.resampling import resample_pcm
from music_algorithms.vocal_swift_f0 import SwiftPitch
POLICY="c546166b1f73258a1e367841ebdfae7cc35022e67fb0058fec14762a7a2c9762"
REMAINDER="49348abdabfb6e1265d7342c51ba69f63dd6366d2eb9be2dd23888b9e47af729"
FRONTIER="bcab170c53f359934e9842c5b97302eb7d61214555096b06e81d6a4283e15267"
CLOCK="2965ba62431ce962f256015790a6b63e2ac05a260e81a46982778cb9373722c2"
RESTORE="b2fd451214d59128f4c8fc0187e1e0f290f3fb71e274cab6faac26c091c23a6f"
WORKER="58b0d08c5b9cb281d65641842febd1fac95efbf8a0374a8023409051bf0968fd"
MODEL="8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4"
MEMBERSHIP="43398fbf2bc1603a9450356de443cda61522a6959d47910432224d82cf664398"
BUDGET={"input_bytes":12*1024**2,"output_bytes":512*1024,"wall_seconds":20,"address_bytes":2*1024**3}
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def exact(p,h):
    b=p.read_bytes();need(sha(b)==h,"exact receipt");return parse(b,4194304)
def window_candidates(timeline,clock):
    need(timeline["clock"]==clock and timeline["columns"]["activity"]==["ref","start_frame","end_frame","state","track","flags","label","rms"],"activity geometry")
    r=clock["sample_rate_hz"];n=clock["frame_count"];names=timeline["dictionaries"]["activity"]["4"]
    need(set(names)=={"vocals","bass","drums","other"},"activity roles")
    table={}
    for x in timeline["events"]["activity"]:
        a,b=x[1:3]
        if b-a!=r or a%r:continue
        k=(a,names[x[4]]);need(k not in table and isinstance(x[7],(int,float)) and np.isfinite(x[7]) and x[7]>=0,"activity row")
        table[k]=x[7]
    candidates=[]
    for a in range(0,n-8*r+1,8*r):
        b=a+8*r
        if a*10<n or b*10>9*n:continue
        if not all((t,k) in table for t in range(a,b,r) for k in names):continue
        v=sum(table[t,"vocals"] for t in range(a,b,r));other=sum(table[t,k] for t in range(a,b,r) for k in names if k!="vocals")
        candidates.append((v/max(other,1e-8),a,b))
    need(len(candidates)>=2,"insufficient activity windows")
    return candidates

def windows(timeline,clock):
    candidates=window_candidates(timeline,clock)
    low=min(candidates,key=lambda x:(x[0],x[1]));high=min((x for x in candidates if x!=low),key=lambda x:(-x[0],x[1]))
    return [{"native_frames":[a,b],"activity_ratio":v,"selection":name} for name,(v,a,b) in (("LOW_ESTIMATED_ACTIVITY",low),("HIGH_ESTIMATED_ACTIVITY",high))]
def scan(w):
    e=w/"v02-r2-e02-integrated-340-7542206333-r2";r=w/"v02-r2-e03-remainder-341-7542671847";c=w/"v02-r1-e08-a02-native-clock-244"
    p=exact(e/"policy-candidate.json",POLICY);q=exact(r/"result.json",REMAINDER);f=exact(r/"fixed20-frontier.private.json",FRONTIER);cl=exact(c/"result.private.json",CLOCK)
    need(q["membership_sha256"]==cl["membership_sha256"]==MEMBERSHIP and f["local_preparation_sha256"]==REMAINDER and f["fixed_denominator"]==p["fixed_denominator"]==q["fixed_denominator"]==20,"cohort pin")
    members={x["ordinal"]:x for x in f["members"]};cr={x["ordinal"]:x for x in cl["rows"]}
    need(set(members)==set(cr)==set(range(1,21)) and set(q["failed_ordinals"])=={6,20},"fixed membership")
    a={x["ordinal"]:x for x in p["rows"]};b={x["ordinal"]:x for x in q["rows"]};need(not set(a)&set(b) and set(a)|set(b)==set(members)-{6,20},"candidate membership")
    results=[];inputs={}
    for i in range(1,21):
        m=members[i];name=f"{i:02}"
        if i in (6,20):
            need(cr[i]["status"]=="FAILED","retained failure");results.append({"ordinal":i,"state":"ORIGINAL_FAILURE_RETAINED","source_sha256":m["source_sha256"]});continue
        row=(a if i in a else b)[i];d=(e if i in a else r)/name
        parent=(d/"candidate-private.json").read_bytes() if i in a else canonical(parse((d/"private/manifest.json").read_bytes(),4194304)["candidate"])
        base={k:(d/"candidate"/k).read_bytes() for k in PARENT_FILES}
        z=demand(parent,base,row["candidate_sha256"]);need(z["source_sha256"]==m["source_sha256"] and cr[i]["status"]=="DONE","candidate source")
        results.append({"ordinal":i,"state":"PARENT_VERIFIED","demand":z,"parent_files":len(base),"provider_state":m["state"]})
        inputs[i]=(parent,base,z,cr[i])
    return results,inputs
def run(w,out,ordinals=(2,3),selection_plan=None,acoustic_observer=None):
    need(isinstance(ordinals,tuple) and 1<=len(ordinals)<=4 and len(set(ordinals))==len(ordinals) and set(ordinals)<=set(range(1,21))-{6,20},"bounded ordinal group")
    started=time.monotonic();scan_rows,inputs=scan(w);print("COHORT",len(scan_rows),len(inputs),"DEMANDS",sum(v[2]["requested"] for v in inputs.values()),flush=True)
    root=w.parent.parent
    restore=exact(root/"operator/storage-cleanup-20261209-192431/native-pcm-plan.json",RESTORE)["items"]
    cfg=parse((w/"config-7f8ca05.json").read_bytes(),4194304);g=cfg["gpu"]["demucs_whisper"]
    need(digest(pathlib.Path(g["python"]))==g["python_sha256"] and digest(pathlib.Path(g["root"])/"models/955717e8-8726e21a.th")==MODEL,"cached CPU runtime/model")
    worker=w/"v02-r2-vocal-pair-341-7543466270/separate_cpu.py";need(digest(worker)==WORKER,"existing separation worker")
    clips=[];witness={};source_rows=[];packages={};separation_seconds=0
    with tempfile.TemporaryDirectory(prefix="r31-new-source-",dir=out.parent) as td:
        scratch=pathlib.Path(td)
        for i in ordinals:
            parent,base,z,cr=inputs[i];src=z["source_sha256"];clock=z["clock"];r=clock["sample_rate_hz"];n=clock["frame_count"]
            x=next(v for v in restore if v["source_sha256"]==src and "/v02-r1-e08-a02-native-clock-244/" in v["clock"])
            need(x["clock_sha256"]==cr["clock_sha256"] and digest(pathlib.Path(x["source"]))==src and digest(pathlib.Path(x["ffmpeg"]))==x["ffmpeg_sha256"],"source/decoder pin")
            receipt=exact(root/x["clock"],x["clock_sha256"]);q=receipt["receipt"];need(receipt["status"]=="DONE" and q["source_sha256"]==src and q["timeline"]==clock and q["decoded_pcm_sha256"]==x["pcm_sha256"],"native clock")
            req=w/"v02-r1-e08-a02-native-clock-244/requests"/f"{i:02}.json";rq=exact(req,receipt["request_sha256"]);need(rq["row"]["source_sha256"]==src and rq["membership_sha256"]==MEMBERSHIP,"source request")
            t=time.monotonic();a=subprocess.run([x["ffmpeg"]]+[x["source"] if v=="<source>" else v for v in x["options"]],capture_output=True,check=True,timeout=45)
            need(not a.stderr and len(a.stdout)==x["bytes"]==n*8 and sha(a.stdout)==x["pcm_sha256"],"decoded PCM exact replay")
            pcm=np.frombuffer(a.stdout,dtype="<f4").reshape(n,2);ws=windows(parse(base["02_TIMELINE_COMPACT.json"],4194304),clock) if selection_plan is None else selection_plan[i]["selected"]
            for j,v in enumerate(sorted(ws,key=lambda a:a["native_frames"][0])):
                lo,hi=v["native_frames"];y,recipe=resample_pcm(pcm[lo:hi],r,44100);need(y.shape==(352800,2) and np.isfinite(y).all(),"clip geometry")
                raw=y.astype("<f4").tobytes();cid=f"e08-{i:02}-{j}"
                (scratch/(cid+"-mix.f32")).write_bytes(raw)
                clips.append({"id":cid,"ordinal":i,"source_sha256":src,"native_frames":[lo,hi],"frames":len(y),"input_sha256":sha(raw),"pcm_sha256":x["pcm_sha256"],**v,"resample":recipe})
            witness[src]={"source_sha256":src,"native_rate":r,"source_frames":n,"clock_receipt_sha256":x["clock_sha256"],"request_sha256":receipt["request_sha256"]}
            source_rows.append({"ordinal":i,"pcm_bytes":len(a.stdout),"pcm_sha256":x["pcm_sha256"],"decode_and_clip_wall_seconds":time.monotonic()-t})
            del pcm,a
        plan={"format":"audio-kg-r31-new-source-clip-plan/1","clips":clips,"model_sha256":MODEL,"worker_sha256":WORKER,"provider_calls":0,"gpu":False,"acceptedClaims":0}
        (scratch/"plan.json").write_bytes(canonical(plan));env=os.environ|{"CUDA_VISIBLE_DEVICES":"","OMP_NUM_THREADS":"4","MKL_NUM_THREADS":"4","OPENBLAS_NUM_THREADS":"4","TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD":"1","HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1"}
        t=time.monotonic();subprocess.run([g["python"],"-B",str(worker),str(scratch),json.dumps(g)],env=env,check=True,timeout=180);separation_seconds=time.monotonic()-t
        sep=parse((scratch/"separation.json").read_bytes(),65536);need(sep["model_load_count"]==1 and sep["gpu"] is False and len(sep["rows"])==len(clips),"separation inventory")
        rows=[]
        for c,s in zip(clips,sep["rows"]):
            need(c["id"]==s["id"],"separation clip binding");rows.append({"clip":c,"separation":s})
        rr={"format":"audio-kg-r2-vocal-paired-dev-result/1","plan_sha256":sha(canonical(plan)),"rows":rows,"model_load_count":1,"provider_calls":0,"gpu":False,"independent_accuracy":"NOT_ASSESSED","production_adoption":False,"acceptedClaims":0}
        if acoustic_observer is not None:return acoustic_observer(scratch,rr,source_rows,separation_seconds)
        raw=canonical(rr);rh=sha(raw);model=SwiftPitch();items=[];t=time.monotonic()
        for i in ordinals:
            parent,base,z,_=inputs[i];src=z["source_sha256"]
            def auth(d,p):return d["source_sha256"]==src and p["parent_sha256"]==z["parent_sha256"] and p["role_receipt_sha256"]==rh
            def read(row,role):return (scratch/(row["clip"]["id"]+"-"+role+".f32")).read_bytes()
            q=consume(parent,base,raw,witness[src],model,expected_parent_sha256=z["parent_sha256"],expected_receipt_sha256=rh,read_role=read,authorize=auth,budget=BUDGET)
            need(q["state"]=="LOCAL_CANDIDATE","actual consumer demand");sides=q["sidecars"];o=q["overlay"];need(len(sides)==2,"clips")
            package={"format":"audio-kg-r31-new-source-candidate/1","source_sha256":src,"parent_sha256":z["parent_sha256"],"batch_sha256":q["batch_sha256"],"overlay":o,"sidecars":sides,"lyrics":"UNKNOWN_NO_ADMITTED_PROVIDER_RETURN","phonemes":"UNKNOWN_NO_REFERENCE","dispatch_authorized":False,"acceptedClaims":0}
            b=canonical(package);need(len(b)<=524288,"compact package cap")
            v=parse(b,524288);need(canonical(compile_overlay(parent,base,v["sidecars"],expected_parent_sha256=z["parent_sha256"],expected_sidecar_batch_sha256=v["batch_sha256"]))==canonical(v["overlay"]),"candidate readback")
            packages[i]=b;items.append({"ordinal":i,"base_cards":sum(len(s["cards"]) for s in q["base_sidecars"]),"new_cards":sum(len(s["cards"]) for s in sides),"resonance_windows":q["windows"],"candidate_sha256":sha(b),"candidate_bytes":len(b),"batch_sha256":q["batch_sha256"],"overlay_request_sha256":o["request_sha256"],"native_intervals":[s["anchor"]["native_support"] for s in sides]})
        analysis_seconds=time.monotonic()-t;tmp=sum(v.stat().st_size for v in scratch.rglob("*") if v.is_file())
    need(not scratch.exists(),"scratch release")
    result={"format":"audio-kg-r31-new-source-pilot/1","scope":"FIXED20_DEMAND_SCAN_AND_BOUNDED_NEW_SOURCE_CANDIDATES","scan":scan_rows,"source_rows":source_rows,"items":items,"plan":plan,"separation_receipt":rr,"separation_receipt_sha256":rh,"separation_wall_seconds":separation_seconds,"analysis_wall_seconds":analysis_seconds,"total_wall_seconds":time.monotonic()-started,"peak_parent_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"temporary_bytes":tmp,"scratch_released":True,"new_pcm_cache_bytes":0,"provider_calls":0,"gpu":False,"production_adoption":False}
    out.mkdir(mode=0o700,exist_ok=False)
    try:
        for i,b in packages.items():
            p=out/f"{i:02}-candidate.json";p.write_bytes(b);need(p.read_bytes()==b,"durable readback")
        b=canonical(result);(out/"result.json").write_bytes(b)
    except BaseException:shutil.rmtree(out);raise
    print("RESULT",sha(b),len(b),json.dumps({k:v for k,v in result.items() if k not in ("scan","plan","separation_receipt")}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);p.add_argument("--ordinals",nargs="+",type=int,default=[2,3]);a=p.parse_args();run(a.work,a.out,tuple(a.ordinals))
