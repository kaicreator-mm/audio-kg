"""Compose retained P05 whole-song observations into existing P08 v2 plan.
No new inference, no stem waveform copy, no SAP role change or publication.
"""
import pathlib,json,sys,io,unittest
import numpy as np
import v02_durable_job as j
import v02_batch_sap_witness as wtn
import p09_native_delivery as delivery
import pipeline_v2_normalize as norm
import pipeline_v2_normalization_quality as q
import sap_v2_contract as c
import sap
import k02_d03_evidence as k02
P=pathlib.Path
KEYS={"pitch":{"frame","hz","valid","rms","native_interval","voiced_coverage"},"timbre":{"native_interval","valid","descriptor","native_support"}}
def join_numeric(role,blocks,clock,interval):
    keys=KEYS[role];a,b=interval;last=a;parts=[]
    for span,raw in blocks:
        c.need(span[0]==last and span[1]>last and span[1]<=b,"P05 block gap or overlap")
        q.numeric(role,raw,span,clock)
        parts.append(q.arrays(raw,keys));last=span[1]
    c.need(bool(parts) and last==b,"P05 block coverage")
    dst=io.BytesIO();np.savez_compressed(dst,**{key:np.concatenate([p[key] for p in parts],axis=0) for key in sorted(keys)})
    raw=dst.getvalue();q.numeric(role,raw,interval,clock);return raw
def combine_events(blocks,kind,interval):
    last=interval[0];seen=set();rows=[]
    for span,raw in blocks:
        a,b=span;c.need(a==last and a<b<=interval[1],"P05 event block coverage")
        last=b
        for line in raw.splitlines():
            x=json.loads(line)
            c.need(x["kind"]==kind and a<=x["start_frame"]<x["end_frame"]<=b and x["id"] not in seen,"P05 event identity")
            seen.add(x["id"]);rows.append(x)
    c.need(last==interval[1],"P05 event tail")
    return b"".join(c.canonical(x)+b"\n" for x in rows)
def compose(w,out,head,assets,n,admission,admission_sha):
    cfg=json.loads(admission);c.need(j.sha(admission)==admission_sha and c.canonical(cfg)==admission and cfg["format"]=="audio-kg-d03-successor-batch/2" and cfg["batch"]=="E09" and cfg["acceptedClaims"]==0,"E09 successor admission")
    member=next(v for v in cfg["members"] if v["ordinal"]==n)
    c.need(len(cfg["members"])==len({v["ordinal"] for v in cfg["members"]})<=6 and n not in (3,10),"fixed successor membership")
    first=w/member["sap_root"]
    attempt=first/"job"/("sap-%02d"%n)/"1"
    terminal=wtn.pin(attempt/"terminal.json",member["sap_terminal_sha256"])
    bv=wtn.pin(attempt/"outputs/result.json",member["sap_result_sha256"])
    c.need(terminal["state"]=="DONE" and terminal["worker_exit"]==terminal["validator_exit"]==0 and bv["ordinal"]==n and bv["batch"]=="E09" and bv["acceptedClaims"]==bv["final_access"]==0,"base witness")
    prior=bv["seal"]
    c.need({k:prior[k] for k in ("source_sha256","build_id","seal_sha256")}==member["parent"],"base anchor")
    first=w/member["sap_root"]
    plan0=j.load(first/"job",member["sap_plan_sha256"])
    f=first/"requests"/("%02d.json"%n);step=next(v for v in plan0["steps"] if v["id"]=="sap-%02d"%n)
    req=wtn.pin(f,step["input_pins"][str(f)])
    src,source,native,x,pp,mm,pt,mt=wtn.inputs(req);clock=pp["prepared"]["clock"]
    root=first/"job"/("sap-%02d"%n)/"1/outputs/delivery/published";sealed=root/source["content_sha256"]/prior["build_id"]
    c.need(sap.verify(sealed,expected_seal=prior["seal_sha256"])==prior["build_id"],"original SAP")
    def verify(stage,payload,terminal):return (stage=="prepare" and payload==pp and terminal==pt) or (stage=="mix_cpu" and payload==mm and terminal==mt)
    schema=(P(req["contract"])/"records.schema.json").read_bytes()
    base,kw=delivery.plan(source,pp,mm,pt,mt,schema,verify_attempt=verify,method_prefix="E09-RETAINED-")
    c.need((sealed/"evidence/p08-plan.json").read_bytes()==base,"original P08 plan")
    d=w/member["producer_root"];batch=wtn.pin(d/"result.private.json",member["producer_checkpoint"])
    z=next(v for v in batch["rows"] if v["ordinal"]==n)
    job=d/("job-%02d"%n);key="d03-full-%02d"%n
    c.need(j.status(job,z["plan_sha256"])["states"]=={key:"DONE"},"full original terminal")
    a=job/key/"1";th=z["terminal_sha256"];rh=z["result_sha256"]
    t=wtn.pin(a/"terminal.json",th);v=wtn.pin(a/"outputs/result.json",rh)
    anchor=dict(source_sha256=source["content_sha256"],build_id=prior["build_id"],seal_sha256=prior["seal_sha256"])
    auth=lambda ss,b,h:(ss,b,h)==(anchor["source_sha256"],anchor["build_id"],anchor["seal_sha256"])
    aa=lambda anc,te,re,o:anc==anchor and te==th and re==rh and o==v
    view=k02.view(root,anchor,a,th,rh,authorize=auth,authorize_attempt=aa)
    cc=wtn.pin(w/member["consumer_path"],member["consumer_checkpoint"])
    vr=next(v for v in cc["rows"] if v["ordinal"]==n)
    c.need(view["view_sha256"]==vr["view_sha256"]==member["view_sha256"] and v["clock"]==clock and z["terminal_sha256"]==member["terminal_sha256"] and z["result_sha256"]==member["result_sha256"] and batch["membership_sha256"]==cfg["membership_sha256"],"retained consumer binding")
    span=v["feature_interval"];rows=v["blocks"];blocks={k:[] for k in ("pitch","timbre","notes","activity")};orig=[]
    for row in rows:
        iv=row["interval"];prefix="blocks/%09d/"%iv[0];pins={}
        for role in blocks:
            path=("features/"+role+".npz") if role in KEYS else ("events/"+role+".jsonl")
            rel=prefix+path
            if rel not in t["artifacts"]:
                c.need(role in ("notes","activity") and row[role]==0,"missing original role")
                data=b""
            else:
                asset=t["artifacts"][rel];data=sap.safe(a/"outputs",rel).read_bytes()
                c.need(len(data)==asset["bytes"] and j.sha(data)==asset["sha256"],"block exact bytes")
                pins[role]=asset["sha256"]
            blocks[role].append((iv,data))
        orig.append(dict(interval=iv,payload_sha256=row["feature_sha256"],assets=pins))
    new={role:join_numeric(role,blocks[role],clock,span) if role in KEYS else combine_events(blocks[role],{"notes":"note","activity":"activity"}[role],span) for role in blocks}
    receipt=c.canonical(dict(format="audio-kg-e09-d03-aggregate-candidate-receipt/1",parent=anchor,terminal_sha256=th,result_sha256=rh,view_sha256=view["view_sha256"],original_blocks=orig,scope=span,unobserved_tail_frames=v["unobserved_tail_frames"],aggregation="CONCATENATE_ORIGINAL_DISJOINT_NATIVE_BLOCKS_NO_REESTIMATION",assets={k:j.sha(b) for k,b in new.items()},acceptedClaims=0))
    plan=json.loads(base);extra={j.sha(receipt):receipt};expected={}
    for role,raw in new.items():
        oid="d03-retained-"+role;h=j.sha(raw);extra[h]=raw
        row=dict(id=oid,role=role,source_sha256=source["content_sha256"],clock=clock,interval=span,status="PARTIAL",reason="Retained estimated stem candidate; no independent reference",receipt_sha256=j.sha(receipt),payload_sha256=h,method="E09-D03-RETAINED-AGGREGATE",correlation_group="E09-D03-RETAINED-AGGREGATE")
        plan["observations"].append(row);expected[oid]=(c.canonical(row),raw)
        if role in KEYS:plan["numeric"].append(oid)
        elif raw:plan["selected"][role]=[oid]
    raw=c.canonical(plan);ph=j.sha(raw)
    def verify_row(row,rec,data):
        oid=row.get("id")
        if oid not in expected:return kw["verify_receipt"](row,rec,data)
        return (c.canonical(row),data)==expected[oid] and rec==receipt and j.digest(a/"terminal.json")==th and j.digest(a/"outputs/result.json")==rh
    from s03_capacity_authorization import CapacityAuthorization
    authority=CapacityAuthorization(raw,receipt,admission,admission_sha,n)
    args=dict(read_blob=lambda h:extra[h] if h in extra else kw["read_blob"](h),authorize=authority,verify_receipt=verify_row)
    report,files=norm.normalize(raw,ph,schema,**args);state=norm.readback(raw,ph,schema,report,files,**args)
    c.need(state["status"]=="PARTIAL" and all(state["roles"][k]["status"]=="PARTIAL" for k in new) and all(state["roles"][k]["status"]=="NOT_RUN" for k in ("lyrics","review","adaptation","stem_vocals","stem_drums","stem_bass","stem_other")),"candidate roles")
    c.need(state["roles"]["notes"]["event_count"]==v["note_candidates"] and state["roles"]["activity"]["event_count"]==v["activity_events"],"original counts")
    for name,b in {"plan.json":raw,"quality.json":report,"aggregate-receipt.json":receipt,**{k+".npz" if k in KEYS else k+".jsonl":b for k,b in new.items()},**{"normalized-"+k+".jsonl":b for k,b in files.items()}}.items():
        (out/name).write_bytes(b)
    c.need(sap.verify(sealed,expected_seal=prior["seal_sha256"])==prior["build_id"],"immutable parent")
    result=dict(format="audio-kg-e09-d03-p08-normalization-witness/1",parent_seal_sha256=prior["seal_sha256"],full_result_sha256=rh,view_sha256=view["view_sha256"],plan_sha256=ph,report_sha256=j.sha(report),blocks=len(rows),interval=span,unobserved_tail_frames=v["unobserved_tail_frames"],notes=state["roles"]["notes"]["event_count"],activity=state["roles"]["activity"]["event_count"],pitch=state["numeric_quality"]["d03-retained-pitch"],timbre=state["numeric_quality"]["d03-retained-timbre"],status="PARTIAL",original_seal_unchanged=True,new_seals=0,new_model_calls=0,new_decode_calls=0,acceptedClaims=0)
    j.atomic(out/"normalized-result.json",result)
    import vocal_runs,s03_feature_references as fr
    ev={k:[json.loads(x) for x in value.splitlines()] for k,value in files.items()}
    N,R=clock["frame_count"],clock["sample_rate_hz"]
    notes=ev["notes"];runs=vocal_runs.measure(notes,[],N,R)["runs"];groups,_=fr.beat_spans(ev["beats"],clock)
    intervals=sum(x["end_frame"]-x["start_frame"]<=30*R for x in [v for v in notes if v["state"]=="CANDIDATE"]+runs+groups+[v for v in ev.get("sections",[]) if v["state"]=="CANDIDATE"])
    capacity=dict(ordinal=n,intervals=intervals,interval_limit=member["limit"],events=sum(map(len,ev.values())),policy=authority.policy,acceptedClaims=0)
    c.need(intervals==member["census_intervals"] and capacity["events"]==member["census_events"],"actual census geometry drift")
    j.atomic(out/"capacity.json",capacity)
    if intervals>member["limit"]:
        z=dict(format="audio-kg-d03-private-feature-successor/1",ordinal=n,state="CAPACITY_REFUSED",capacity=capacity,normalization_checkpoint_sha256=j.digest(out/"normalized-result.json"),original_seal_unchanged=True,new_seals=0,model_calls=0,source_decode_calls=0,acceptedClaims=0)
        j.atomic(out/"result.private.json",z);return dict(checkpoint_sha256=j.digest(out/"result.private.json"),**z)
    import p08_staged_output as p08
    import s03_indexed_successor as s03
    import k01_indexed_successor as k01
    import s04_publication as s04
    import k02_evidence_profile as profile
    import catalog,sqlite3
    contract=P(req["contract"]);nc=delivery.NativeClock.restore(src,native,x,authorize=lambda v:v==native and verify("prepare",pp,pt))
    def producer(fmt):return c.canonical(dict(format=fmt,head=head,assets=assets,acceptedClaims=0))
    a08=out/"p08";a03=out/"s03";a01=out/"k01";pub=out/"published"
    for d0 in (a08,a03,a01,pub):d0.mkdir(mode=0o700)
    p=p08.stage(a08,src,nc,contract,raw,ph,report,files,producer_head=head,producer_manifest=producer("audio-kg-p08-producer/1"),**args)
    print("SUCCESSOR_P08",p["build_id"],flush=True)
    verify_kw=dict(authorize=args["authorize"],verify_receipt=args["verify_receipt"])
    ss=s03.stage(a08,a03,src,nc,contract,ph,j.sha(report),producer("audio-kg-s03-producer/1"),**verify_kw)
    print("SUCCESSOR_S03",ss["interval_parts"],ss["relation_parts"],flush=True)
    params=(a08,a03,contract,ph,j.sha(report),ss["bundle_sha256"],ss["producer_sha256"])
    kk=k01.stage(a08,a03,a01,src,nc,contract,ph,j.sha(report),ss["bundle_sha256"],ss["producer_sha256"],producer("audio-kg-k01-producer/1"),**verify_kw)
    print("SUCCESSOR_K01",kk["knowledge_parts"],flush=True)
    pins={i:kk[i] for i in ("build_id","manifest_sqlite_sha256","manifest_md_sha256")}
    def recheck(path,expected):
        return path==a01 and expected==pins and k01.readback(a08,a03,a01,contract,ph,j.sha(report),ss["bundle_sha256"],ss["producer_sha256"],kk["knowledge_sha256"],kk["producer_sha256"],**verify_kw)==kk
    final,new_seal=s04.publish(a01,pub,pins,verify_stage=recheck)
    print("SUCCESSOR_S04",new_seal["seal_sha256"],flush=True)
    anchor_new={k:new_seal[k] for k in ("source_sha256","build_id","seal_sha256")}
    auth_new=lambda s,b,h:(s,b,h)==(anchor_new["source_sha256"],anchor_new["build_id"],anchor_new["seal_sha256"])
    vnew=profile.profile(pub,anchor_new,authorize=auth_new)
    c.need(profile.readback(pub,anchor_new,vnew,authorize=auth_new)==vnew and vnew["acceptedClaims"]==0 and all(i["professional_state"]=="NO_RETAINED_FINDING" for i in vnew["dimensions"].values()),"new K02 readback")
    db=sqlite3.connect(out/"catalog.sqlite")
    try:
        catalog.create(db);catalog.register(db,final,max_parts=20000,require_complete=True)
        count=catalog.verify_complete_kind(db,final,"song_knowledge",max_parts=20000)
        c.need(count==kk["knowledge_parts"],"complete catalog")
    finally:db.close()
    c.need(sap.verify(sealed,expected_seal=prior["seal_sha256"])==prior["build_id"],"parent retained")
    j.atomic(out/"profile.json",vnew)
    result=dict(format="audio-kg-d03-private-feature-successor/1",head=head,ordinal=n,state="DONE",capacity=capacity,parent_seal_sha256=prior["seal_sha256"],parent_build_id=prior["build_id"],normalization_checkpoint_sha256=j.digest(out/"normalized-result.json"),p08=p,s03=ss,k01=kk,seal_sha256=new_seal["seal_sha256"],build_id=new_seal["build_id"],profile_sha256=vnew["profile_sha256"],knowledge_queries=count,roles={k:v["status"] for k,v in vnew["roles"].items()},professional_findings=0,creative_plans=0,rights="UNKNOWN",acceptedClaims=0,source_decode_calls=0,model_calls=0,original_seal_unchanged=True,publication="PRIVATE_LOCAL_ONLY")
    j.atomic(out/"result.private.json",result);return dict(checkpoint_sha256=j.digest(out/"result.private.json"),**result)
class Tests(unittest.TestCase):
    def test_event_gap(self):
        with self.assertRaises(ValueError):combine_events([([0,2],b""),([3,4],b"")],"note",[0,4])
    def test_event_overlap(self):
        with self.assertRaises(ValueError):combine_events([([0,3],b""),([2,4],b"")],"note",[0,4])
    def test_complete_empty(self):
        self.assertEqual(combine_events([([0,2],b""),([2,4],b"")],"note",[0,4]),b"")
if __name__=="__main__":
    w,out,head,assets,n,admission,admission_sha=sys.argv[1:]
    print("D03_SUCCESSOR_RESULT "+json.dumps(compose(P(w),P(out),head,json.loads(P(assets).read_bytes()),int(n),P(admission).read_bytes(),admission_sha),sort_keys=True),flush=True)
