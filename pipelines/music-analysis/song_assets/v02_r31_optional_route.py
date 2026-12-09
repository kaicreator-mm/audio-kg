"""R3.1 bounded candidate controller using existing strategy and CPU adapter.
Trusted pinned pilot only; no production ledger, provider, or source authority.
"""
import argparse,contextlib,io,json,os,pathlib,sys,tempfile
from pipeline_v2_strategy import professional_candidate
from pipeline_v2_local_process import run_json,Limits
from evaluate_v02_r31_role_consumer import run,RECEIPT,OVERLAY,exact
from evaluate_v02_r31_local_handoff import PARENTS
from v02_r31_local_handoff import canonical,sha,need,readback,PARENT_FILES,EXT,PROMPT
BUDGET={"input_bytes":12*1024**2,"output_bytes":512*1024,"wall_seconds":20,"address_bytes":2*1024**3}

def context(work,ordinal):
    need(type(ordinal)==int and ordinal in PARENTS,"pilot ordinal")
    d=work/"v02-r3-cpu-models-376-7546381358"
    h=next(x for x in exact(d/"vocal-overlay-17300d09.json",OVERLAY,1048576)["items"] if x["ordinal"]==ordinal)
    p=work/h["parent_locator"];parent=(p/"candidate-private.json").read_bytes()
    need(sha(parent)==PARENTS[ordinal],"parent pin")
    base={k:(p/"candidate"/k).read_bytes() for k in PARENT_FILES}
    old=work/"v02-r2-vocal-pair-341-7543466270"
    src=h["overlay"]["anchor"]["source_sha256"]
    rows=[r for r in exact(old/"result.json",RECEIPT,1048576)["rows"] if r["clip"]["source_sha256"]==src]
    need(len(rows)==2,"paired clips")
    paths=[old/(r["clip"]["id"]+"-"+role+".f32") for r in rows for role in ("vocals","residual")]
    return src,parent,base,paths

def plan(work,ordinal,requested,budget,*,inputs_available=True):
    src,parent,base,paths=context(work,ordinal)
    sizes=[p.stat().st_size for p in paths if p.is_file() and not p.is_symlink()] if inputs_available else []
    return professional_candidate(source_sha256=src,parent_sha256=sha(parent),role_receipt_sha256=RECEIPT,requested=requested,role_bytes=sizes,budget=budget)

def execute(work,ordinal,p,*,expected_plan_sha256,scratch_parent,inputs_available=True):
    need(sha(canonical(p))==expected_plan_sha256 and p==plan(work,ordinal,p["requested"],p["budget"],inputs_available=inputs_available),"plan drift")
    common={"plan_sha256":expected_plan_sha256,"source_sha256":p["source_sha256"],"ordinal":ordinal,"fallback":p["fallback"],"acceptedClaims":0,"dispatch_authorized":False,"production_adoption":False}
    if p["state"]=="NO_CHANGE":return common|{"state":"NO_CHANGE","reason":p["reason"],"process_launched":False,"scratch_released":True}
    b=p["budget"];outcome=None
    with tempfile.TemporaryDirectory(prefix="r31-role-",dir=scratch_parent) as td:
        root=pathlib.Path(td);out=root/"output"
        env=os.environ.copy();env.update(CUDA_VISIBLE_DEVICES="",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1")
        res=run_json([sys.executable,"-B","-m","v02_r31_optional_route","--worker",str(work),str(ordinal),str(out)],cwd=root,env=env,limits=Limits(b["wall_seconds"],b["address_bytes"],65536,b["output_bytes"]))
        obs={k:v for k,v in res.items() if k!="payload"}
        if res["status"]!="DONE":
            outcome=common|{"state":"NO_CHANGE","reason":"WORKER_"+res["status"],"process_launched":True,"process":obs}
        else:
            try:
                z=res["payload"];need(set(z)=={"result_sha256"},"worker result contract")
                raw=(out/"result.json").read_bytes();need(sha(raw)==z["result_sha256"],"result pin")
                r=json.loads(raw);name=f"{ordinal:02}";dest=out/name
                files=[out/"result.json",out/"role-evidence.json",dest/"handoff.json",dest/EXT,dest/PROMPT]
                need(set(x for x in out.rglob("*") if x.is_file())==set(files) and all(not x.is_symlink() for x in files),"scratch inventory")
                size=sum(x.stat().st_size for x in files);need(size<=b["output_bytes"],"aggregate output cap")
                need(sha((out/"role-evidence.json").read_bytes())==r["batch_sha256"] and r["roles"]==4 and r["same_role_evidence"]==4 and len(r["items"])==1,"role evidence pin")
                src,parent,base,_=context(work,ordinal);item=r["items"][0];need(item["ordinal"]==ordinal and item["source_sha256"]==src==p["source_sha256"],"source result")
                rb=readback((dest/"handoff.json").read_bytes(),parent,base,{k:(dest/k).read_bytes() for k in (EXT,PROMPT)},expected_manifest_sha256=item["manifest_sha256"])
                need(rb["cards"]==r["new_cards"]==r["prior_cards"]==r["exact_same_cards"] and rb["source_sha256"]==src,"evidence repeatability")
                outcome=common|{"state":"LOCAL_CANDIDATE_REPLAY_VERIFIED","reason":p["reason"],"process_launched":True,"process":obs,"output_bytes":size,"role_evidence":r["same_role_evidence"],"cards":rb["cards"],"manifest_sha256":item["manifest_sha256"],"worker_result_sha256":sha(raw),"consumed":rb}
            except (ValueError,OSError,KeyError,TypeError):
                outcome=common|{"state":"NO_CHANGE","reason":"OUTPUT_VERIFICATION_FAILED","process_launched":True,"process":obs}
    need(not root.exists(),"scratch release")
    return outcome|{"scratch_released":True,"retained_worker_files":0}

def worker(work,ordinal,out):
    with contextlib.redirect_stdout(io.StringIO()):run(work,out,(ordinal,))
    print(json.dumps({"result_sha256":sha((out/"result.json").read_bytes())}))

def evaluate(work,out):
    rows=[]
    with tempfile.TemporaryDirectory(prefix="r31-controller-",dir=out.parent) as td:
        for i in (5,8):
            for name,requested,available,budget in (("requested",True,True,BUDGET),("disabled",False,True,BUDGET),("missing_inputs",True,False,BUDGET),("budget",True,True,BUDGET|{"input_bytes":1})):
                p=plan(work,i,requested,budget,inputs_available=available)
                q=execute(work,i,p,expected_plan_sha256=sha(canonical(p)),scratch_parent=td,inputs_available=available)
                rows.append({"case":name,"plan":p,"result":q})
        need(not list(pathlib.Path(td).iterdir()),"controller scratch release")
    summary={"format":"audio-kg-r31-optional-route-result/1","scope":"LOCAL_PILOT_CANDIDATE_ONLY","rows":rows,"success":sum(x["result"]["state"]=="LOCAL_CANDIDATE_REPLAY_VERIFIED" for x in rows),"fallback":sum(not x["result"]["process_launched"] for x in rows),"cards":sum(x["result"].get("cards",0) for x in rows),"all_scratch_released":all(x["result"]["scratch_released"] for x in rows),"new_audio_cache_bytes":0}
    b=canonical(summary)
    with out.open("xb") as f:f.write(b)
    print("RESULT",sha(b),len(b),json.dumps({"success":summary["success"],"fallback":summary["fallback"],"cards":summary["cards"],"scratch":summary["all_scratch_released"],"rows":[{"case":x["case"],"ordinal":x["result"]["ordinal"],"state":x["result"]["state"],"reason":x["result"]["reason"],"process":x["result"].get("process"),"output_bytes":x["result"].get("output_bytes")} for x in rows]}),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--worker",action="store_true");a.add_argument("work",type=pathlib.Path);a.add_argument("arg");a.add_argument("out",nargs="?",type=pathlib.Path);v=a.parse_args()
    if v.worker:worker(v.work,int(v.arg),v.out)
    else:evaluate(v.work,pathlib.Path(v.arg))
