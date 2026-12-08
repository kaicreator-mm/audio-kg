import pathlib,json,sys,subprocess,collections
import v02_durable_job as j
P=pathlib.Path
w,r=map(P,sys.argv[1:]);head="0fd469ddd76c23dcc0cda3242a7c7e92e64e2d17";a=w/"v02-r1-e09-a02-native-clock-244-63ef2e13";ah="34f89610d91756a89c3220c4f2ef25cfa4747a9c0ae069f92c11a170fbb5707f";mem="5732dc849edf932c96d6a354c1f677c431bec7eed80db28ed055b607e5b5e5c5"
old=w/"v02-r1-e08-full-mix-315-75a37560";C=old/"code"
assert j.digest(a/"result.private.json")==ah
v=json.loads((a/"result.private.json").read_bytes());assert v["membership_sha256"]==mem and v["terminal"]==20 and v["valid"]==18
assert j.digest(old/"result.private.json")=="1b9925c0bba15810b16ef7ca9ea01783023eb6305f5c519d57da37d93fe6f3d4"
oldresult=json.loads((old/"result.private.json").read_bytes());assert j.digest(old/"job/plan.json")==oldresult["plan_sha256"]
op=json.loads((old/"job/plan.json").read_bytes())
pins={k:h for k,h in op["steps"][0]["input_pins"].items() if k.startswith(str(C)+"/") or "/wave-1/objects/" in k}
assert all(j.digest(P(k))==h for k,h in pins.items())
for f in (r/"code").glob("*.py"):pins[str(f)]=j.digest(f)
comment=json.loads((r/"code/comment.json").read_bytes());assert comment["id"]==7526681704 and mem in comment["body"] and ah in comment["body"]
pins[str(r/"code/comment.json")]=j.digest(r/"code/comment.json")
pins[str(a/"result.private.json")]=ah
members=[x["ordinal"] for x in v["rows"] if x["status"]=="DONE"];assert len(members)==18 and set(range(1,21))-set(members)=={3,10}
bh=j.digest(C/"binding.json");assert bh=="8c742a72b1a7a65744c85915d9c240a814e0ed33104f322f6f3b9bb71f00e2c6"
def stage(mode,p02=None):
 d=r/mode;d.mkdir(mode=0o700);(d/"job").mkdir(mode=0o700);(d/"requests").mkdir(mode=0o700)
 ph=j.digest(p02/"result.private.json") if p02 else None
 adm=dict(scope="RETAINED_P02_FULL_MIX_LOCAL",execution_authorized=True,batch="E09",membership_sha256=mem,a02_sha256=ah,comment_id=comment["id"],acceptedClaims=0,stages=[mode],members=members,p02_sha256=ph,binding_sha256=bh)
 ad=d/"admission.json";j.atomic(ad,adm);adsha=j.digest(ad)
 worker=r/"code"/("v02_batch_retained_prepare_worker.py" if mode=="prepare" else "v02_batch_retained_full_mix_worker.py")
 steps=[];lim=(2 if mode=="prepare" else 80)*1024**2
 for n in members:
  row=v["rows"][n-1];ar=a/"job"/("clock-%02d"%n)/"1";cr=json.loads((ar/"outputs/clock.json").read_bytes());oldreq=json.loads((a/"requests"/("%02d.json"%n)).read_bytes())
  src=P("/mnt/e/Music/MM")/oldreq["row"]["path"]
  req=dict(format="audio-kg-retained-prepare-request/2" if mode=="prepare" else "audio-kg-retained-full-mix-request/2",batch="E09",ordinal=n,a02_root=str(a),a02_sha256=ah,membership_sha256=mem,admission_comment=comment["id"],admission_path=str(ad),admission_sha256=adsha,prepare_recipe_sha256=j.digest(worker))
  pp=dict(pins);pp.update({str(ad):adsha,str(ar/"terminal.json"):row["terminal_sha256"],str(ar/"outputs/clock.json"):row["clock_sha256"],str(ar/"outputs/native.f32"):cr["receipt"]["decoded_pcm_sha256"],str(a/"requests"/("%02d.json"%n)):cr["request_sha256"],str(src):cr["source_sha256"]})
  if p02:
   prior=json.loads((p02/"result.private.json").read_bytes());pr=next(x for x in prior["rows"] if x["ordinal"]==n);q=p02/"job"/("prepare-%02d"%n)/"1"
   req.update(p02_root=str(p02),p02_sha256=ph,binding_path=str(C/"binding.json"),binding_sha256=bh,recipe_sha256=j.digest(worker))
   pp.update({str(p02/"result.private.json"):ph,str(q/"terminal.json"):pr["terminal_sha256"],str(q/"outputs/result.json"):pr["result_sha256"]})
   for f in ("intent.json","unified.sqlite"):pp[str(q/"outputs"/f)]=j.digest(q/"outputs"/f)
  rp=d/"requests"/("%02d.json"%n);j.atomic(rp,req);rh=j.digest(rp);pp[str(rp)]=rh
  argv=[sys.executable,str(worker)];steps.append(dict(id=("prepare-" if mode=="prepare" else "full-mix-")+("%02d"%n),source_sha256=cr["source_sha256"],recipe_sha256=j.digest(worker),argv=argv+["run",str(rp),rh],verify_argv=argv+["verify",str(rp),rh],input_pins=pp,attempts=1,wall_seconds=240,output_bytes=lim))
 plan=dict(format="audio-kg-v02-durable-job/1",admission_sha256=adsha,head=head,membership_sha256=mem,steps=steps,limits=dict(attempts=18,wall_seconds=4320,output_bytes=18*lim,min_memory_bytes=6*1024**3,min_disk_bytes=16*1024**3,file_bytes=lim))
 j.atomic(d/"job/plan.json",plan);pin=j.digest(d/"job/plan.json");print("STAGE_PLAN",mode,pin,flush=True)
 rc=subprocess.run([sys.executable,"-B",str(C/"v02_durable_job.py"),"run",str(d/"job"),pin]).returncode
 status=j.status(d/"job",pin);rows=[]
 for s in steps:
  q=d/"job"/s["id"]/"1";n=int(s["id"][-2:]);t=json.loads((q/"terminal.json").read_bytes());assert t["state"]=="DONE" and t["worker_exit"]==t["validator_exit"]==0
  z=json.loads((q/"outputs/result.json").read_bytes());z.update(terminal_sha256=j.digest(q/"terminal.json"),result_sha256=j.digest(q/"outputs/result.json"));rows.append(z)
  if mode=="prepare":z["stage_receipt_sha256"]=z["stage_receipt"]["receipt_sha256"]
 assert rc==0 and len(rows)==18 and all(x=="DONE" for x in status["states"].values())
 result=dict(format="audio-kg-v02-batch-retained-stage-result/2",batch="E09",head=head,membership_sha256=mem,plan_sha256=pin,fixed=20,rows=rows,final_access=0,acceptedClaims=0,actual_prepare=18 if mode=="prepare" else 0,actual_mix=18 if mode=="mix" else 0,new_source_decode_calls=0,provider_calls=0,gpu_calls=0,preflight_failures=[3,10],resource_reservations=status["reserved"])
 j.atomic(d/"result.private.json",result);print("STAGE_RESULT "+json.dumps(dict(mode=mode,checkpoint_sha256=j.digest(d/"result.private.json"),**result),sort_keys=True),flush=True)
 return d
p=stage("prepare");stage("mix",p)
