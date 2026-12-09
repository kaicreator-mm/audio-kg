"""Actual prior two-song parent demand and new descriptor consumption, not new audio separation."""
import argparse,collections,pathlib,resource,time,tempfile,sys,os,shutil
from v02_r31_professional_consumer import *
from evaluate_v02_r31_role_consumer import witnesses,RECEIPT
from evaluate_v02_r31_local_handoff import BATCH,OVERLAY,PARENTS,exact
from v02_r31_local_handoff import compose,readback,EXT,PROMPT
from v02_r3_vocal_overlay import condition
from music_algorithms.vocal_swift_f0 import SwiftPitch
from pipeline_v2_local_process import run_json,Limits
def run(work,out):
    d=work/"v02-r3-cpu-models-376-7546381358";old=work/"v02-r2-vocal-pair-341-7543466270"
    batch=exact(d/"vocal-sidecar-9f7e1589.json",BATCH,1048576);hist=exact(d/"vocal-overlay-17300d09.json",OVERLAY,1048576)
    ws=witnesses(work,batch);rr=(old/"result.json").read_bytes()
    # Exact retained receipt format checked before consumer authorization.
    print("RECEIPT_FORMAT",parse(rr,1048576)["format"],flush=True)
    prior={s["anchor"]["clip_id"]:s["cards"] for s in batch["requests"] if s["anchor"]["native_support"] and "witness" in s["anchor"]["native_support"]}
    model=SwiftPitch();results=[];negatives=0;retained={};start=time.process_time()
    budget={"input_bytes":12*1024**2,"output_bytes":512*1024,"wall_seconds":20,"address_bytes":2*1024**3}
    with tempfile.TemporaryDirectory(prefix="r31-descriptors-",dir=out.parent) as td:
        root=pathlib.Path(td)
        for h in hist["items"]:
            i=h["ordinal"];p=work/h["parent_locator"];parent=(p/"candidate-private.json").read_bytes()
            base={k:(p/"candidate"/k).read_bytes() for k in PARENT_FILES};src=h["overlay"]["anchor"]["source_sha256"]
            def load(row,role):return (old/(row["clip"]["id"]+"-"+role+".f32")).read_bytes()
            def auth(d,p):return d["source_sha256"]==src and p["parent_sha256"]==PARENTS[i] and p["role_receipt_sha256"]==RECEIPT
            q=consume(parent,base,rr,ws[src],model,expected_parent_sha256=PARENTS[i],expected_receipt_sha256=RECEIPT,read_role=load,authorize=auth,budget=budget)
            need(q["state"]=="LOCAL_CANDIDATE","actual SAP gap")
            def no_read(*args):raise AssertionError("invalid input reached PCM consumer")
            for bad_receipt,bad_witness,bad_auth in ((b"{}",ws[src],auth),(rr,ws[src]|{"source_sha256":"f"*64},auth),(rr,ws[src],lambda d,p:False)):
                try:consume(parent,base,bad_receipt,bad_witness,model,expected_parent_sha256=PARENTS[i],expected_receipt_sha256=RECEIPT,read_role=no_read,authorize=bad_auth,budget=budget)
                except ValueError:negatives+=1
                else:raise AssertionError("invalid consumer input accepted")
            fallback=consume(parent,base,rr,ws[src],model,expected_parent_sha256=PARENTS[i],expected_receipt_sha256=RECEIPT,read_role=no_read,authorize=auth,budget=budget|{"input_bytes":1})
            need(fallback["state"]=="NO_CHANGE" and fallback["plan"]["reason"]=="BUDGET_UNAVAILABLE","no-consumption fallback")
            sides=q["sidecars"];o=q["overlay"]
            hh={"overlay":o,"historical_return_sha256":h["historical_return_sha256"],"historical_intervals":h["historical_intervals"],"rows":[{"clip_id":s["anchor"]["clip_id"],"conditioning":condition(s,h["historical_intervals"],kind="PROVIDER_LYRIC_INTERVAL_CANDIDATE",provenance_sha256=h["historical_return_sha256"])} for s in sides]}
            returned=(work/"v02-r2-e08-canary-336-7540309980"/f"{i:02}"/"private/GEMINI_RESULT.json").read_bytes()
            m,ext=compose(parent,base,sides,hh,returned,parent_sha256=PARENTS[i],batch_sha256=q["batch_sha256"])
            dest=root/f"{i:02}";dest.mkdir()
            for k,v in ext.items():(dest/k).write_bytes(v)
            mb=canonical(m);(dest/"handoff.json").write_bytes(mb)
            rb=readback((dest/"handoff.json").read_bytes(),parent,base,{k:(dest/k).read_bytes() for k in (EXT,PROMPT)},expected_manifest_sha256=sha(mb))
            retained[f"{i:02}"]={k:(dest/k).read_bytes() for k in (EXT,PROMPT,"handoff.json")}
            n=0;metrics=collections.Counter()
            for s in sides:
                b=prior[s["anchor"]["clip_id"]];need(all(k in s["cards"] and canonical(v)==canonical(s["cards"][k]) for k,v in b.items()),"base evidence regression")
                n+=len(b);metrics.update(v["metric"] for k,v in s["cards"].items() if k not in b)
            need(sum(metrics.values())==rb["cards"]-n,"descriptor coverage")
            results.append({"ordinal":i,"demand":q["demand"],"plan":q["plan"],"base_cards":n,"added_cards":dict(metrics),"windows":q["windows"],"batch_sha256":q["batch_sha256"],"handoff_sha256":sha(mb),"readback":rb})
        # Actual existing bounded executor controls, no source worker changes.
        controls=[]
        for name,code in (("TIMEOUT","import time;time.sleep(5)"),("NONZERO_EXIT","raise SystemExit(3)"),("STREAM_LIMIT","print('x'*100000)")):
            with tempfile.TemporaryDirectory(prefix="fault-",dir=root) as fd:
                q=run_json([sys.executable,"-B","-c",code],cwd=fd,env=os.environ|{"CUDA_VISIBLE_DEVICES":""},limits=Limits(1,256*1024**2,4096,8192))
                need(q["status"]==name,"real fault outcome");controls.append({"name":name,"status":q["status"],"exit":q["exit_code"],"wall_seconds":q["wall_seconds"]})
            need(not pathlib.Path(fd).exists(),"fault scratch released")
        tmp=sum(x.stat().st_size for x in root.rglob("*") if x.is_file())
    need(not root.exists(),"scratch release")
    z={"format":"audio-kg-r31-professional-consumer-eval/1","scope":"REAL_RETAINED_ROLE_CANDIDATE_ONLY","items":results,"faults":controls,"temporary_bytes":tmp,"input_negative_rejections":negatives,"budget_nonconsumption":2,"scratch_released":True,"retained_candidate_bytes":sum(len(v) for g in retained.values() for v in g.values()),"cpu_seconds":time.process_time()-start,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"new_audio_cache_bytes":0,"production_adoption":False}
    # Retain compact validated candidate package for future consumers, not raw PCM.
    out.mkdir(mode=0o700,exist_ok=False)
    try:
        for name,g in retained.items():
            dest=out/name;dest.mkdir(mode=0o700)
            for k,v in g.items():
                with (dest/k).open("xb") as f:f.write(v)
                need((dest/k).read_bytes()==v,"durable candidate readback")
        b=canonical(z)
        with (out/"result.json").open("xb") as f:f.write(b)
    except BaseException:shutil.rmtree(out);raise
    print("RESULT",sha(b),len(b),b.decode(),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args();run(a.work,a.out)
