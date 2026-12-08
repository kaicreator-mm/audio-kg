"""Bounded local successor controller. No audio inference or new decode.
Fixed cohort manifest pinned by caller; each admitted member has one attempt.
"""
import concurrent.futures as cf
import hashlib,json,pathlib,subprocess,sys,time
import v02_durable_job as j
import sap_v2_contract as c
P=pathlib.Path
COHORT="57606f1933f8a38384adce5c5f199547f0e1ad483c5944c57f52c39607546a2a"
CENSUS="0da60fcd4d19d154fc73877715af76b84e74198f9710887cdeb93668c18920e6"
WAVES=[
("scale01","v02-r1-e08-d03-scale01-315-ec3f588f","afb20bd873dfa2111f4d9248410c0c64a8cbc21690aca10d9b1a09481faa1473","b05abb6df53c40aa8856b4c82cf0b773a250df43b158dcbf443a816525fa2a73",[10,17,13]),
("scale02","v02-r1-e08-d03-scale02-315-6af9f18d","388a3f37604559335263e54bbcf501f2833c010d55fe125cfe04399b866f21d9","07c80d16598f1489882ebc57fdfa0dde674745834421bafeab2c03ec8ce8c813",[18,15]),
("scale03","v02-r1-e08-d03-scale03-315-c8a83845","1a3b9590d27e4f8cf712e1072add4febb75533b1780c9a424fee9e33dc61df03","6697f1dbbd91ebc97ce0bb5e921b2f842dbc0f23b42a8a1cc721071340829f1f",[9,7,14]),
("scale04","v02-r1-e08-d03-scale04-315-c2ff8b34","5bda08b58aa9a20c0f4c420b0b94988557a36a1fc9c646b716640d9f823c8005","3b25e8c2056fe00c54ec5da0e2fd727106f6f7f0aef3ddff0b9a9112a6f68db2",[2,16,19]),
("scale05","v02-r1-e08-d03-scale05-315-2e9a004f","f26fdfd598ac147ea244513a5f6fdbd89a85f579145a92bdb251b2adc7b955c3","d4b96d47cab7670eccc7792f7119ba47b24635ed19a8e02b6592ab73f4406bba",[3,8]),
("scale06","v02-r1-e08-d03-scale06-315-13558a2d","346c47c8b6203c634ecb58f27f28e0409ad0526f71e035f08d9e6b6fcab7bb36","b99a686c411fdaa4b0c4e7cfd03a8afc75aea15670c7428c6d407e804d0b887c",[11,5])]
def pin(p,h):
    j.need(p.is_file() and not p.is_symlink() and j.digest(p)==h,"exact receipt")
    return json.loads(p.read_bytes())
def manifest(w,members,comment,previous):
    j.need(type(comment) is int and comment>0 and 0<len(members)<=6 and len(set(members))==len(members),"bounded membership")
    q=pin(w/"v02-r1-e08-sap-cumulative-244-a9ab9245.json",COHORT)
    census=pin(w/"v02-r1-e08-d03-capacity-census-all-315-5fa9cae9/result.private.json",CENSUS)
    j.need(census["actual"]==18 and q["valid_sap"]==18,"fixed corpus")
    # Previous successes are explicitly pinned; no duplicate successor execution.
    done={1,4,12}
    for path,h in previous:
        z=pin(w/path,h)
        j.need(z["state"]=="DONE" and z["original_seal_unchanged"] and z["acceptedClaims"]==0,"prior successor")
        done.add(z["ordinal"])
    j.need(not set(members)&done,"already completed member")
    rows=[]
    for n in members:
        wave,producer,ph,ch,_=next(v for v in WAVES if n in v[4])
        cp="v02-r1-e08-d03-wave-consumer-317-ecc708ec/"+wave+"/result.private.json"
        p=next(v for v in pin(w/producer/"result.private.json",ph)["rows"] if v["ordinal"]==n)
        k=next(v for v in pin(w/cp,ch)["rows"] if v["ordinal"]==n)
        z=next(v for v in census["rows"] if v["ordinal"]==n);s=next(v for v in q["rows"] if v["ordinal"]==n)
        v=pin(w/producer/("job-%02d"%n)/("d03-full-%02d"%n)/"1/outputs/result.json",p["result_sha256"])
        j.need(p["state"]==k["state"]=="DONE" and k["readback"] and p["terminal_sha256"]==k["terminal_sha256"] and p["result_sha256"]==k["result_sha256"],"producer consumer identity")
        limit=512 if z["intervals"]<=512 else 1024
        j.need(z["intervals"]<=limit and z["relation_limit_24000_pass"] and z["feature_pair_limit_1M_pass"],"measured capacity")
        rows.append(dict(ordinal=n,limit=limit,parent=dict(source_sha256=v["source_sha256"],build_id=s["build_id"],seal_sha256=s["seal_sha256"]),terminal_sha256=p["terminal_sha256"],result_sha256=p["result_sha256"],view_sha256=k["view_sha256"],producer_root=producer,producer_checkpoint=ph,consumer_path=cp,consumer_checkpoint=ch,sap_root="v02-r1-e08-sap-batch-315-eede806c" if n in (2,3) else "v02-r1-e08-sap-suffix-315-ae0d7bed",sap_plan_sha256="0b67c7ef84638f29c7d8cb542f05f2f3fb00799fbc04cb7ae8329fc750345e59" if n in (2,3) else "9d65175583b47d7382bed175b1a6b44f950509e178358d245d1a03f8bff9863e",census_intervals=z["intervals"],census_events=z["events"]))
    return c.canonical(dict(format="audio-kg-d03-successor-batch/1",admission_comment=comment,census_sha256=CENSUS,cohort_sha256=COHORT,members=rows,previous_successes=previous,acceptedClaims=0))
def execute(w,out,head,assets,ad,adsha,slots):
    cfg=pin(ad,adsha);j.need(1<=slots<=3 and cfg["cohort_sha256"]==COHORT and cfg["census_sha256"]==CENSUS,"controller scope")
    j.resources(out,dict(min_memory_bytes=16*1024**3,min_disk_bytes=16*1024**3))
    def run(m):
        n=m["ordinal"];dest=out/("%02d"%n);log=out/("%02d.log"%n)
        j.need(not dest.exists() and not log.exists(),"one attempt")
        dest.mkdir(mode=0o700);start=time.monotonic()
        try:
            j.resources(out,dict(min_memory_bytes=8*1024**3,min_disk_bytes=12*1024**3))
            with log.open("xb") as f:
                p=subprocess.run([sys.executable,"-B",str(P(__file__).with_name("v02_d03_private_successor_batch.py")),str(w),str(dest),head,str(assets),str(n),str(ad),adsha],stdout=f,stderr=subprocess.STDOUT,timeout=300)
            rc=p.returncode
        except subprocess.TimeoutExpired:rc=124
        except (ValueError,OSError) as e:rc=125;log.write_text(str(e))
        size=sum(p.stat().st_size for p in dest.rglob("*") if p.is_file())
        z=None;h=None;f=dest/"result.private.json"
        if f.is_file():
            h=j.digest(f);z=pin(f,h)
        state="DONE" if rc==0 and z and z["state"]=="DONE" and z["ordinal"]==n and z["original_seal_unchanged"] and z["acceptedClaims"]==z["model_calls"]==z["source_decode_calls"]==0 else "FAILED_OR_REFUSED"
        if size>256*1024**2:state="OUTPUT_BUDGET_EXCEEDED"
        row=dict(ordinal=n,state=state,exit_code=rc,elapsed_seconds=time.monotonic()-start,retained_bytes=size,checkpoint_sha256=h,result=z,log_sha256=j.digest(log) if log.exists() else None)
        j.atomic(out/("terminal-%02d.json"%n),row)
        print("SUCCESSOR_MEMBER "+json.dumps({k:v for k,v in row.items() if k!="result"},sort_keys=True),flush=True)
        return row
    with cf.ThreadPoolExecutor(max_workers=slots) as pool:rows=list(pool.map(run,cfg["members"]))
    result=dict(format="audio-kg-d03-successor-batch-result/1",head=head,admission_sha256=adsha,rows=rows,actual=sum(x["state"]=="DONE" for x in rows),acceptedClaims=0)
    j.atomic(out/"result.private.json",result);print("SUCCESSOR_BATCH_RESULT "+json.dumps(dict(checkpoint_sha256=j.digest(out/"result.private.json"),**result),sort_keys=True),flush=True)
    return 0 if result["actual"]==len(rows) else 1
if __name__=="__main__":
    mode,w,out,*args=sys.argv[1:];w,out=P(w),P(out)
    if mode=="manifest":
        members,comment,previous=args
        data=manifest(w,[int(x) for x in members.split(",")],int(comment),json.loads(P(previous).read_bytes()))
        j.need(not (out/"admission.json").exists(),"fresh admission")
        (out/"admission.json").write_bytes(data);print("ADMISSION",j.sha(data),flush=True)
    elif mode=="run":
        head,assets,ad,adsha,slots=args
        sys.exit(execute(w,out,head,P(assets),P(ad),adsha,int(slots)))
    else:raise ValueError("mode")
