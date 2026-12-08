"""Compose retained P05 whole-song observations into existing P08 v2 plan.
No new inference, no stem waveform copy, no SAP role change or publication.
"""
import pathlib,json,sys,io,unittest
import numpy as np
import v02_durable_job as j
import v02_e08_sap_witness as wtn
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
def compose(w,out):
    first=w/"v02-r1-e08-sap-witness-315-6c6a69cf"
    prior=wtn.pin(first/"result.private.json","68803b55d33c99e568108731cec230acd76778e3cabf98b1677dabf8e2d7baa6")
    plan0=j.load(first/"job","87d790946eeffe1e004de03c6e1c6b11fbf5e688680bfa7779aa6fd836b660b5")
    f=first/"request.json";req=wtn.pin(f,plan0["steps"][0]["input_pins"][str(f)])
    src,source,native,x,pp,mm,pt,mt=wtn.inputs(req);clock=pp["prepared"]["clock"]
    root=first/"job/sap-witness-01/1/outputs/delivery/published";sealed=root/source["content_sha256"]/prior["build_id"]
    c.need(sap.verify(sealed,expected_seal=prior["seal_sha256"])==prior["build_id"],"original SAP")
    def verify(stage,payload,terminal):return (stage=="prepare" and payload==pp and terminal==pt) or (stage=="mix_cpu" and payload==mm and terminal==mt)
    schema=(P(req["contract"])/"records.schema.json").read_bytes()
    base,kw=delivery.plan(source,pp,mm,pt,mt,schema,verify_attempt=verify,method_prefix="E08-RETAINED-")
    c.need((sealed/"evidence/p08-plan.json").read_bytes()==base,"original P08 plan")
    d=w/"v02-r1-e08-d03-full-315-2feebe39";z=wtn.pin(d/"result.private.json","d9e516320ab93aee6ef0254e1ea864c01f34d8993bcd4431778b009823712e81")
    c.need(j.status(d/"job",z["plan_sha256"])["states"]=={"d03-full-01":"DONE"},"full original terminal")
    a=d/"job/d03-full-01/1";th=z["terminal_sha256"];rh=z["result_sha256"]
    t=wtn.pin(a/"terminal.json",th);v=wtn.pin(a/"outputs/result.json",rh)
    anchor=dict(source_sha256=source["content_sha256"],build_id=prior["build_id"],seal_sha256=prior["seal_sha256"])
    auth=lambda ss,b,h:(ss,b,h)==(anchor["source_sha256"],anchor["build_id"],anchor["seal_sha256"])
    aa=lambda anc,te,re,o:anc==anchor and te==th and re==rh and o==v
    view=k02.view(root,anchor,a,th,rh,authorize=auth,authorize_attempt=aa)
    vr=wtn.pin(w/"v02-r1-e08-d03-k02-317-53828153/whole-result.private.json","f7cedb7aade2b118dc3428fad3b16439e5d2b3ad2644caeaaaa4509b9d9c720f")
    c.need(view["view_sha256"]==vr["view_sha256"] and v["clock"]==clock,"retained consumer binding")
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
    receipt=c.canonical(dict(format="audio-kg-e08-d03-aggregate-candidate-receipt/1",parent=anchor,terminal_sha256=th,result_sha256=rh,view_sha256=view["view_sha256"],original_blocks=orig,scope=span,unobserved_tail_frames=v["unobserved_tail_frames"],aggregation="CONCATENATE_ORIGINAL_DISJOINT_NATIVE_BLOCKS_NO_REESTIMATION",assets={k:j.sha(b) for k,b in new.items()},acceptedClaims=0))
    plan=json.loads(base);extra={j.sha(receipt):receipt};expected={}
    for role,raw in new.items():
        oid="d03-retained-"+role;h=j.sha(raw);extra[h]=raw
        row=dict(id=oid,role=role,source_sha256=source["content_sha256"],clock=clock,interval=span,status="PARTIAL",reason="Retained estimated stem candidate; no independent reference",receipt_sha256=j.sha(receipt),payload_sha256=h,method="E08-D03-RETAINED-AGGREGATE",correlation_group="E08-D03-RETAINED-AGGREGATE")
        plan["observations"].append(row);expected[oid]=(c.canonical(row),raw)
        if role in KEYS:plan["numeric"].append(oid)
        elif raw:plan["selected"][role]=[oid]
    raw=c.canonical(plan);ph=j.sha(raw)
    def verify_row(row,rec,data):
        oid=row.get("id")
        if oid not in expected:return kw["verify_receipt"](row,rec,data)
        return (c.canonical(row),data)==expected[oid] and rec==receipt and j.digest(a/"terminal.json")==th and j.digest(a/"outputs/result.json")==rh
    args=dict(read_blob=lambda h:extra[h] if h in extra else kw["read_blob"](h),authorize=lambda p:p==raw,verify_receipt=verify_row)
    report,files=norm.normalize(raw,ph,schema,**args);state=norm.readback(raw,ph,schema,report,files,**args)
    c.need(state["status"]=="PARTIAL" and all(state["roles"][k]["status"]=="PARTIAL" for k in new) and all(state["roles"][k]["status"]=="NOT_RUN" for k in ("lyrics","review","adaptation","stem_vocals","stem_drums","stem_bass","stem_other")),"candidate roles")
    c.need(state["roles"]["notes"]["event_count"]==v["note_candidates"] and state["roles"]["activity"]["event_count"]==v["activity_events"],"original counts")
    for name,b in {"plan.json":raw,"quality.json":report,"aggregate-receipt.json":receipt,**{k+".npz" if k in KEYS else k+".jsonl":b for k,b in new.items()},**{"normalized-"+k+".jsonl":b for k,b in files.items()}}.items():
        (out/name).write_bytes(b)
    c.need(sap.verify(sealed,expected_seal=prior["seal_sha256"])==prior["build_id"],"immutable parent")
    result=dict(format="audio-kg-e08-d03-p08-normalization-witness/1",parent_seal_sha256=prior["seal_sha256"],full_result_sha256=rh,view_sha256=view["view_sha256"],plan_sha256=ph,report_sha256=j.sha(report),blocks=len(rows),interval=span,unobserved_tail_frames=v["unobserved_tail_frames"],notes=state["roles"]["notes"]["event_count"],activity=state["roles"]["activity"]["event_count"],pitch=state["numeric_quality"]["d03-retained-pitch"],timbre=state["numeric_quality"]["d03-retained-timbre"],status="PARTIAL",original_seal_unchanged=True,new_seals=0,new_model_calls=0,new_decode_calls=0,acceptedClaims=0)
    j.atomic(out/"result.private.json",result);return dict(checkpoint_sha256=j.digest(out/"result.private.json"),**result)
class Tests(unittest.TestCase):
    def test_event_gap(self):
        with self.assertRaises(ValueError):combine_events([([0,2],b""),([3,4],b"")],"note",[0,4])
    def test_event_overlap(self):
        with self.assertRaises(ValueError):combine_events([([0,3],b""),([2,4],b"")],"note",[0,4])
    def test_complete_empty(self):
        self.assertEqual(combine_events([([0,2],b""),([2,4],b"")],"note",[0,4]),b"")
if __name__=="__main__":print("D03_P08_RESULT "+json.dumps(compose(P(sys.argv[1]),P(sys.argv[2])),sort_keys=True),flush=True)
