import pathlib,json,sys,subprocess,concurrent.futures as cf
import v02_durable_job as j
from v02_d03_retained_full_batch import MODEL
P=pathlib.Path
from v02_e09_d03_wave_scope import recovery_policy,read_descriptor
w,r,descriptor=map(P,sys.argv[1:4]);desc=read_descriptor(descriptor,sys.argv[4]);mode=sys.argv[5];j.need(mode in ("prepare","dispatch"),"mode");head="2b9f32a69dbb69afa880f9d981bbec2963c74f61";a=w/"v02-r1-e09-a02-native-clock-244-63ef2e13";stage=w/"v02-r1-e09-retained-stages-315-0fd469dd";p=stage/"prepare";m=stage/"mix"
ah="34f89610d91756a89c3220c4f2ef25cfa4747a9c0ae069f92c11a170fbb5707f";ph="a31e65dd08c22dcf200d2292ccce383bc8f07fc2213d2f2b5b2af32d090709f5";mh="78e4b010eb6774c6c30ff34b03da7e52370867ca13316e178d3a672bb28c8b6b";mem="5732dc849edf932c96d6a354c1f677c431bec7eed80db28ed055b607e5b5e5c5"
def pin(q,h):
 assert j.digest(q)==h;return json.loads(q.read_bytes())
ac,pc,mc=[pin(d/"result.private.json",h) for d,h in ((a,ah),(p,ph),(m,mh))]
assert ac["membership_sha256"]==pc["membership_sha256"]==mc["membership_sha256"]==mem and ac["valid"]==pc["actual_prepare"]==mc["actual_mix"]==18
prev=w/"v02-r1-e08-d03-scale06-315-13558a2d";old=pin(prev/"result.private.json","346c47c8b6203c634ecb58f27f28e0409ad0526f71e035f08d9e6b6fcab7bb36");op=j.load(prev/"job-11",old["rows"][0]["plan_sha256"]);C=prev/"code"
pins={k:h for k,h in op["steps"][0]["input_pins"].items() if k.startswith(str(C)+"/")}
assert len(pins)==192 and all(j.digest(P(k))==h for k,h in pins.items())
cfg=w/"config-7f8ca05.json";ch=j.digest(cfg);g=json.loads(cfg.read_bytes())["gpu"]["demucs_whisper"];weight=P(g["root"])/"models/955717e8-8726e21a.th";assert j.digest(weight)==MODEL and j.digest(P(g["python"]).resolve())==g["python_sha256"]
comment=json.loads((r/"code/comment.json").read_bytes());assert comment["id"]==desc["comment_id"] and mem in comment["body"] and mh in comment["body"] and desc["membership_sha256"]==mem
members=desc["members"];attempted={}; recovery=desc.get("recovery")
for item in desc["prior_waves"]:
    old=pin(w/item["relative_root"]/"result.private.json",item["checkpoint_sha256"])
    j.need(old["membership_sha256"]==mem and old["pitch_freeze_sha256"]==desc["freeze_sha256"],"prior wave identity")
    for x in old["rows"]:
        j.need(x["ordinal"] not in attempted,"duplicate prior wave");attempted[x["ordinal"]]=x
        if recovery is not None and x["ordinal"]==recovery["ordinal"]:
            n=x["ordinal"]; job0=w/item["relative_root"]/("job-%02d"%n); key0="d03-full-%02d"%n
            term0=job0/key0/"1/terminal.json"
            terminal=pin(term0,recovery["terminal_sha256"])
            j.need(j.status(job0,recovery["plan_sha256"])["states"]=={key0:"FAILED"} and terminal["state"]=="FAILED"
                   and terminal["worker_exit"]==1 and terminal["validator_exit"] is None,"failed attempt readback")
            pins[str(term0)]=recovery["terminal_sha256"];pins[str(job0/"plan.json")]=recovery["plan_sha256"]
    pins[str(w/item["relative_root"]/"result.private.json")]=item["checkpoint_sha256"]
model_budget,wall_budget,workers=recovery_policy(members,[x["ordinal"] for x in ac["rows"] if x["status"]=="DONE"],attempted,recovery)
if recovery is not None:
    head=recovery["head"]
    j.need(r==w/("v02-r1-e09-d03-recovery-%02d-315"%members[0]),"single recovery root")
    j.need(str(recovery["terminal_sha256"]) in comment["body"] and str(recovery["plan_sha256"]) in comment["body"] and head in comment["body"],"recovery admission binding")
freeze=w/desc["freeze_relative_path"];fh=desc["freeze_sha256"];ref=pin(freeze,fh)
j.need(ref["membership_sha256"]==mem and ref["a02_sha256"]==ah and len(ref["members"])==6,"freeze identity")
frozen=[]
for item in ref["members"]:
    n=item["ordinal"];row=ac["rows"][n-1];v=pin(a/"job"/("clock-%02d"%n)/"1/outputs/clock.json",row["clock_sha256"]);clock=v["receipt"]["timeline"];R=clock["sample_rate_hz"];N=clock["frame_count"];start=N//(3*R)*R
    j.need(start+20*R<=N,"frozen interval")
    frozen.append(dict(ordinal=n,source_sha256=v["source_sha256"],clock_sha256=row["clock_sha256"],native_interval=[start,start+20*R],rate=R))
j.need(ref["members"]==frozen,"freeze drift")
print("PITCH_FREEZE_REUSED",fh,flush=True)
pins[str(descriptor)]=sys.argv[4]
pins[str(freeze)]=fh
ad=dict(format="audio-kg-d03-local-admission/1",scope="CPU_FULL_CANDIDATE",execution_authorized=True,batch="E09",membership_sha256=mem,comment_id=comment["id"],members=members,a02_sha256=ah,p02_sha256=ph,mix_sha256=mh,config_sha256=ch,pitch_freeze_sha256=fh,acceptedClaims=0)
if recovery is not None: ad["recovery_budget"]=recovery
if mode=="prepare":
    j.need(not (r/"admission.json").exists(),"fresh admission")
    j.atomic(r/"admission.json",ad)
else:j.need(json.loads((r/"admission.json").read_bytes())==ad,"admission drift")
adh=j.digest(r/"admission.json")
pins.update({str(q):j.digest(q) for q in (r/"code").iterdir() if q.is_file()})
pins.update({str(cfg):ch,str(weight):MODEL,str(P(g["python"]).resolve()):g["python_sha256"],str(r/"admission.json"):adh,str(a/"result.private.json"):ah,str(p/"result.private.json"):ph,str(m/"result.private.json"):mh})
worker=r/"code/v02_d03_retained_full_batch.py";recipe=j.sha(j.canonical(pins));jobs=[]
j.resources(r,dict(min_memory_bytes=16*1024**3,min_disk_bytes=16*1024**3))
for n in members:
 row=ac["rows"][n-1];pr=next(x for x in pc["rows"] if x["ordinal"]==n);mr=next(x for x in mc["rows"] if x["ordinal"]==n)
 d=a/"job"/("clock-%02d"%n)/"1";q=p/"job"/("prepare-%02d"%n)/"1";u=m/"job"/("full-mix-%02d"%n)/"1";v=pin(d/"outputs/clock.json",row["clock_sha256"])
 pp=dict(pins);pp.update({str(d/"outputs/clock.json"):row["clock_sha256"],str(d/"terminal.json"):row["terminal_sha256"],str(d/"outputs/native.f32"):v["receipt"]["decoded_pcm_sha256"],str(q/"terminal.json"):pr["terminal_sha256"],str(q/"outputs/result.json"):pr["result_sha256"],str(u/"terminal.json"):mr["terminal_sha256"],str(u/"outputs/result.json"):mr["result_sha256"]})
 req=dict(format="audio-kg-d03-retained-full-batch/2",batch="E09",ordinal=n,runtime=str(w),admission_comment=comment["id"],admission_path=str(r/"admission.json"),admission_sha256=adh,a02_root=str(a),p02_root=str(p),mix_root=str(m),a02_sha256=ah,p02_sha256=ph,mix_sha256=mh,membership_sha256=mem,config_sha256=ch,contract=str(C/"docs/architecture/v020/song-assets"))
 if recovery is not None: req["recovery_budget"]=recovery
 f=r/("request-%02d.json"%n)
 if mode=="prepare":j.atomic(f,req)
 else:j.need(json.loads(f.read_bytes())==req,"request drift")
 rh=j.digest(f);pp[str(f)]=rh
 job=r/("job-%02d"%n);
 if mode=="prepare":job.mkdir(mode=0o700)
 argv=[sys.executable,str(worker)];key="d03-full-%02d"%n
 plan=dict(format="audio-kg-v02-durable-job/1",admission_sha256=adh,head=head,membership_sha256=mem,steps=[dict(id=key,source_sha256=v["source_sha256"],recipe_sha256=recipe,argv=argv+["run",str(f),rh],verify_argv=argv+["verify",str(f),rh],input_pins=pp,attempts=1,wall_seconds=wall_budget,output_bytes=640*1024**2)],limits=dict(attempts=1,wall_seconds=wall_budget,output_bytes=640*1024**2,min_memory_bytes=8*1024**3,min_disk_bytes=12*1024**3,file_bytes=128*1024**2))
 if mode=="prepare":j.atomic(job/"plan.json",plan)
 else:
    j.need(json.loads((job/"plan.json").read_bytes())==plan and not (job/key).exists(),"plan drift or prior attempt")
 jobs.append((n,job,j.digest(job/"plan.json"),key))
 print("D03_PLAN",n,jobs[-1][2],flush=True)
if mode=="prepare":
    receipt=dict(format="audio-kg-e09-d03-prepared-wave/1",descriptor_sha256=sys.argv[4],admission_sha256=adh,pitch_freeze_sha256=fh,plans=[dict(ordinal=n,plan_sha256=h) for n,_,h,_ in jobs],actual=0,acceptedClaims=0)
    j.atomic(r/"prepared.private.json",receipt);print("PREPARED_WAVE "+json.dumps(dict(checkpoint_sha256=j.digest(r/"prepared.private.json"),**receipt),sort_keys=True),flush=True);sys.exit(0)
prepared=pin(r/"prepared.private.json",sys.argv[6]);j.need(prepared["descriptor_sha256"]==sys.argv[4] and prepared["admission_sha256"]==adh and prepared["plans"]==[dict(ordinal=n,plan_sha256=h) for n,_,h,_ in jobs],"prepared plan binding")
def run(args):
 n,job,h,key=args;rc=subprocess.run([sys.executable,"-B",str(C/"v02_durable_job.py"),"run",str(job),h]).returncode
 state=j.status(job,h)["states"][key];q=job/key/"1";row=dict(ordinal=n,plan_sha256=h,state=state,exit_code=rc)
 if (q/"terminal.json").is_file():
  t=json.loads((q/"terminal.json").read_bytes());row.update(terminal_sha256=j.digest(q/"terminal.json"),wall_seconds=t.get("wall_seconds"),worker_exit=t.get("worker_exit"),validator_exit=t.get("validator_exit"))
 if state=="DONE":
  v=json.loads((q/"outputs/result.json").read_bytes());assert v["ordinal"]==n and v["model_calls"]==1 and v["new_decode_calls"]==v["gpu_calls"]==v["provider_calls"]==v["acceptedClaims"]==v["final_access"]==v["model_input_persisted_bytes"]==0
  row.update(result_sha256=j.digest(q/"outputs/result.json"),output_bytes=sum(x["bytes"] for x in t["artifacts"].values()),clock=v["clock"],summary={k:v[k] for k in ("feature_interval","unobserved_tail_frames","paired_frames","valid_frames","note_candidates","activity_events","relative_residual","lag","model_calls","reference_quality","individual_stem_alignment")},blocks=len(v["blocks"]))
 print("D03_MEMBER",json.dumps(row,sort_keys=True),flush=True);return row
with cf.ThreadPoolExecutor(max_workers=workers) as pool:rows=list(pool.map(run,jobs))
out=dict(format="audio-kg-e09-d03-local-wave-result/1",head=head,membership_sha256=mem,pitch_freeze_sha256=fh,admission_sha256=adh,rows=rows,actual=sum(x["state"]=="DONE" for x in rows),acceptedClaims=0)
j.atomic(r/"result.private.json",out);print("D03_E09_RESULT "+json.dumps(dict(checkpoint_sha256=j.digest(r/"result.private.json"),**out),sort_keys=True),flush=True)
sys.exit(0 if out["actual"]==len(members) else 1)
