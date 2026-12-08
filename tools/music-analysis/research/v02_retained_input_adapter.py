"""Portable, read-only binding of retained successor inputs. Never dispatches.
Caller must authenticate the descriptor hash and exact evidence scope separately.
"""
import json,pathlib
import v02_durable_job as j
P=pathlib.Path
def safe(root,rel):
    root=root.resolve(strict=True);p=P(rel)
    j.need(isinstance(rel,str) and not p.is_absolute() and p.parts and all(x not in ("..",".") for x in p.parts),"relative path")
    q=root
    for x in p.parts:
        q=q/x
        j.need(not q.is_symlink(),"symlink forbidden")
    j.need(q.resolve(strict=True).is_relative_to(root),"outside runtime")
    return q
def pin(root,rel,h):
    p=safe(root,rel)
    j.need(p.is_file() and j.PIN.fullmatch(h) and p.stat().st_size<=32*1024**2 and j.digest(p)==h,"exact metadata pin")
    return json.loads(p.read_bytes())
def unique(rows,key):
    v={x[key]:x for x in rows};j.need(len(v)==len(rows),"duplicate "+key);return v
def budget(row,census):
    n=census["intervals"];ev=census["events"]
    j.need(j.integer(n,0,1024) and j.integer(ev,0,12000) and row["limit"]==(512 if n<=512 else 1024)
        and row["census_intervals"]==n and row["census_events"]==ev and census["relation_limit_24000_pass"] is True and census["feature_pair_limit_1M_pass"] is True
        and j.integer(census["relation_candidates"],0,24000) and j.integer(census["legacy_feature_pair_upper"],0,1000000),"capacity evidence")
def resolve(root,descriptor,expected,*,authorize):
    j.need(j.sha(descriptor)==expected and authorize(descriptor) is True,"descriptor authority")
    d=json.loads(descriptor)
    j.need(j.canonical(d)==descriptor and d["format"]=="audio-kg-v02-retained-input-binding/1" and d["purpose"]=="READ_ONLY_REGRESSION" and d["acceptedClaims"]==0 and d["execution_authorized"] is False,"binding scope")
    cohort=pin(root,**d["cohort"]);census=pin(root,**d["census"]);wave=pin(root,**d["wave"])
    j.need(cohort["fixed"]==20 and cohort["valid_sap"]==census["actual"]==len(cohort["rows"])==len(census["rows"]) and cohort["final_access"]==0 and cohort["acceptedClaims"]==census["acceptedClaims"]==wave["acceptedClaims"]==0,"cohort scope")
    j.need(wave["format"]=="audio-kg-d03-successor-batch/1" and wave["cohort_sha256"]==census["cohort_sha256"]==d["cohort"]["h"] and wave["census_sha256"]==d["census"]["h"] and 0<len(wave["members"])<=6,"wave pins")
    a=unique(cohort["rows"],"ordinal");b=unique(census["rows"],"ordinal");m=unique(wave["members"],"ordinal")
    j.need(set(a)==set(b) and set(m)<=set(a),"fixed valid membership")
    sources=set();out=[]
    for n,r in m.items():
        j.need(j.integer(n,1,20),"ordinal")
        budget(r,b[n]);parent=r["parent"];ss=parent["source_sha256"]
        j.need(ss not in sources and all(j.PIN.fullmatch(parent[k]) for k in ("source_sha256","build_id","seal_sha256")) and parent["build_id"]==a[n]["build_id"] and parent["seal_sha256"]==a[n]["seal_sha256"],"parent identity")
        sources.add(ss)
        sr=safe(root,r["sap_root"]);sp=j.load(safe(sr,"job"),r["sap_plan_sha256"]);step=unique(sp["steps"],"id")["sap-%02d"%n]
        request=safe(sr,"requests/%02d.json"%n);rh=step["input_pins"].get(str(request))
        req=pin(sr,"requests/%02d.json"%n,rh)
        j.need(step["source_sha256"]==ss and req["ordinal"]==n and req["membership_sha256"]==sp["membership_sha256"],"original SAP request")
        sealed=safe(sr,"job/sap-%02d/1/outputs/delivery/published/%s/%s"%(n,ss,parent["build_id"]))
        seal=pin(sealed,"seal.json",parent["seal_sha256"])
        j.need(seal["content_sha256"]==ss and seal["build_id"]==parent["build_id"] and j.digest(safe(sealed,"manifest.sqlite"))==seal["manifest_sqlite_sha256"],"current parent seal/index")
        pr=safe(root,r["producer_root"]);prod=pin(pr,"result.private.json",r["producer_checkpoint"]);p=unique(prod["rows"],"ordinal")[n]
        cons=pin(root,r["consumer_path"],r["consumer_checkpoint"]);k=unique(cons["rows"],"ordinal")[n]
        j.need(prod["acceptedClaims"]==cons["acceptedClaims"]==k["acceptedClaims"]==0 and cons["wave_checkpoint_sha256"]==r["producer_checkpoint"] and cons["cohort_sha256"]==d["cohort"]["h"] and p["state"]==k["state"]=="DONE" and k["readback"] is True and p["terminal_sha256"]==k["terminal_sha256"]==r["terminal_sha256"] and p["result_sha256"]==k["result_sha256"]==r["result_sha256"] and k["view_sha256"]==r["view_sha256"],"producer/consumer pins")
        job=safe(pr,"job-%02d"%n);plan=j.load(job,p["plan_sha256"]);key="d03-full-%02d"%n
        j.need(unique(plan["steps"],"id")[key]["source_sha256"]==ss and plan["membership_sha256"]==sp["membership_sha256"],"producer plan binding")
        t=pin(job,key+"/1/terminal.json",r["terminal_sha256"]);v=pin(job,key+"/1/outputs/result.json",r["result_sha256"])
        j.need(t["state"]=="DONE" and t["worker_exit"]==t["validator_exit"]==v["acceptedClaims"]==0 and v["source_sha256"]==ss and v["ordinal"]==n and v["clock"]["sample_rate_hz"]==b[n]["rate"],"terminal source clock")
        clock=v["clock"];N,R=clock["frame_count"],clock["sample_rate_hz"]
        j.need(j.integer(N,1,2**40) and R in (44100,48000) and clock["source_channels"]==2 and v["feature_interval"]==[0,N//R*R] and v["unobserved_tail_frames"]==N%R,"native support")
        out.append(dict(ordinal=n,parent=parent,clock=clock,request_rel=str(request.relative_to(root.resolve())),request_sha256=rh,producer_plan_sha256=p["plan_sha256"],terminal_sha256=r["terminal_sha256"],result_sha256=r["result_sha256"],view_sha256=r["view_sha256"],limit=r["limit"],census_intervals=r["census_intervals"],census_events=r["census_events"]))
    return dict(format="audio-kg-v02-retained-input-binding-result/1",descriptor_sha256=expected,rows=out,actual=len(out),execution_authorized=False,acceptedClaims=0)
def dispatch_gate(recipe,*,authorize):
    # This adapter emits no worker argv. A candidate config cannot be a runtime admission.
    j.need(recipe["execution_authorized"] is True and recipe["status"]=="ADMITTED" and recipe["membership"] is not None and recipe["selected_count"]==20 and all(recipe["dependency_state"].get(k)=="ACCEPTED" for k in recipe["required_dependencies"]) and authorize(recipe) is True,"batch not admitted")
    return "READY_FOR_SEPARATE_EXACT_RUNTIME_PLAN"
