"""Batch-bound private SAP/K02 witness over actual retained A02/P02/full-mix receipts.

No new decode/feature/provider, no P09 reservation fabrication. The controller
pins the code, input assets and scope in a B02 plan before invoking this worker.
"""
import pathlib,os,sys,json,sqlite3,hashlib
import numpy as np
import sap
import sap_v2_contract as c
import pipeline_v2_prepare as prep
import pipeline_v2_ledger as ledger
import p09_native_delivery as delivery
import k02_evidence_profile as profile
import unified
from knowledge_consumption import integrity
from unittest.mock import patch
from source_clock import NativeClock
P=pathlib.Path
def pin(p,h):
    b=p.read_bytes();c.need(sap.digest(b)==h,"witness input pin");return json.loads(b)
def check_artifacts(root,terminal):
    c.need(terminal["state"]=="DONE" and terminal["worker_exit"]==terminal["validator_exit"]==0,"witness terminal")
    for name,a in terminal["artifacts"].items():
        f=sap.safe(root,name)
        c.need(f.stat().st_size==a["bytes"] and sap.file_sha(f)==a["sha256"],"witness artifact bytes")
def check_scope(req,ad):
    c.need(req["format"]=="audio-kg-batch-sap-witness-request/2" and req["batch"] in ("E08","E09","E10") and ad["format"]=="audio-kg-batch-sap-local-admission/1" and ad["scope"]=="RETAINED_MIX_SAP_ONLY" and ad["execution_authorized"] is True and ad["acceptedClaims"]==0 and req["batch"]==ad["batch"] and req["admission_comment"]==ad["comment_id"] and type(req["ordinal"]) is int and req["ordinal"] in ad["members"] and all(req[k]==ad[k] for k in ("membership_sha256","a02_sha256","p02_sha256","mix_sha256")),"SAP witness scope")
    c.need(len(ad["members"])==len(set(ad["members"]))<=20 and all(type(x) is int and 1<=x<=20 for x in ad["members"]),"SAP witness fixed membership")
def inputs(req):
    n=req["ordinal"];MEM=req["membership_sha256"]
    ad=pin(P(req["admission_path"]),req["admission_sha256"])
    check_scope(req,ad)
    a,p,m=map(P,(req["a02_root"],req["p02_root"],req["mix_root"]))
    az=pin(a/"result.private.json",req["a02_sha256"]);pz=pin(p/"result.private.json",req["p02_sha256"]);mz=pin(m/"result.private.json",req["mix_sha256"])
    c.need(all(z["membership_sha256"]==MEM and z["final_access"]==0 for z in (az,pz,mz)) and az["valid"]==pz["actual_prepare"]==mz["actual_mix"]==18,"witness membership")
    ar=az["rows"][n-1];pr=next(x for x in pz["rows"] if x["ordinal"]==n);mr=next(x for x in mz["rows"] if x["ordinal"]==n)
    c.need(ar["ordinal"]==pr["ordinal"]==mr["ordinal"]==n and ar["status"]=="DONE" and pr["quality_status"]=="MEASURED" and mr["status"]=="OBSERVED","witness fixed valid member")
    d=a/"job"/("clock-%02d"%n)/"1";q=p/"job"/("prepare-%02d"%n)/"1";t=m/"job"/("full-mix-%02d"%n)/"1"
    at=pin(d/"terminal.json",ar["terminal_sha256"]);pt=pin(q/"terminal.json",pr["terminal_sha256"]);mt=pin(t/"terminal.json",mr["terminal_sha256"])
    for folder,term in ((d,at),(q,pt),(t,mt)):check_artifacts(folder/"outputs",term)
    cr=pin(d/"outputs/clock.json",ar["clock_sha256"]);rr=pin(a/"requests"/("%02d.json"%n),cr["request_sha256"])
    src=P("/mnt/e/Music/MM")/rr["row"]["path"]
    c.need(src.resolve().is_relative_to(P("/mnt/e/Music/MM").resolve()) and not src.is_symlink(),"witness source")
    native=cr["receipt"];clock={k:native["timeline"][k] for k in ("sample_rate_hz","frame_count","source_channels")}
    x=np.memmap(d/"outputs/native.f32",dtype="<f4",mode="r",shape=(clock["frame_count"],clock["source_channels"]))
    prepare_raw=(q/"outputs/result.json").read_bytes();prepare=pin(q/"outputs/result.json",pr["result_sha256"])
    mix_raw=(t/"outputs/result.json").read_bytes();mix=pin(t/"outputs/result.json",mr["result_sha256"])
    raw=(q/"outputs/intent.json").read_bytes();ih=prepare["intent_sha256"];source=json.loads(raw)["source"]
    c.need(sap.digest(raw)==ih and sap.file_sha(src)==source["content_sha256"]==cr["source_sha256"]==mix["source_sha256"],"witness source identity")
    def validate(v):
        b=c.canonical(v["prepared"]);return prep.verify_pcm(b,x,sap.digest(b),source)["native"]==native and v["decode_calls"]==0 and v["a02_terminal_sha256"]==ar["terminal_sha256"] and v["a02_clock_sha256"]==ar["clock_sha256"]
    db=sqlite3.connect((q/"outputs/unified.sqlite").as_uri()+"?mode=ro&immutable=1",uri=True)
    try:receipt,pp=ledger.read_receipt(db,raw,"prepare",{},ih,validate=validate)
    finally:db.close()
    c.need(receipt==prepare["stage_receipt"] and receipt["receipt_sha256"]==pr["stage_receipt_sha256"] and sap.digest(c.canonical(pp))==prepare["payload_sha256"],"witness P02 original")
    db=sqlite3.connect((t/"outputs/unified.sqlite").as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        mm,mi=integrity.read(db,source["content_sha256"],"v02-r1:retained-full-mix-candidate",mix["stage_identity"],unified.identity)
        integrity.check_history(db,source["content_sha256"],"v02-r1:retained-full-mix-candidate",mix["stage_identity"],mm,unified.identity)
    finally:db.close()
    c.need(mm["input"]==mi and mi["p02_receipt_sha256"]==receipt["receipt_sha256"] and mi["a02_terminal_sha256"]==ar["terminal_sha256"] and mi["pcm_sha256"]==native["decoded_pcm_sha256"] and sap.digest(c.canonical(mm))==mix["payload_sha256"] and mm["observation"]["interval"]==[0,clock["frame_count"]] and mix["new_decode_calls"]==mix["new_prepare_calls"]==0 and mix["new_resample_calls"]==(0 if req["batch"]=="E08" else 1),"witness full mix origin")
    return src,source,native,x,pp,mm,prepare_raw,mix_raw
def main(action,request,pin_sha,folder):
    req=pin(request,pin_sha);src,source,native,x,pp,mm,pt,mt=inputs(req)
    root=folder/"delivery";contract=P(req["contract"])
    def authorize(s):return s==source
    def verify(stage,payload,terminal):return (stage=="prepare" and payload==pp and terminal==pt) or (stage=="mix_cpu" and payload==mm and terminal==mt)
    def view(seal):
        anchor={k:seal[k] for k in ("source_sha256","build_id","seal_sha256")}
        auth=lambda a,b,h:(a,b,h)==(anchor["source_sha256"],anchor["build_id"],anchor["seal_sha256"])
        v=profile.profile(root/"published",anchor,authorize=auth)
        c.need(v["rights"]=="UNKNOWN" and v["acceptedClaims"]==0 and all(y["professional_state"]=="NO_RETAINED_FINDING" for y in v["dimensions"].values()) and not v["plans"],"witness missing professional boundary")
        return v,anchor,auth
    if action=="verify":
        result=json.loads((folder/"result.json").read_bytes());v,anchor,auth=view(result["seal"])
        c.need(json.loads((folder/"profile.json").read_bytes())==v and profile.readback(root/"published",anchor,v,authorize=auth)==v,"witness K02 profile readback")
        c.need(result["profile_sha256"]==v["profile_sha256"] and result["acceptedClaims"]==result["new_decode_calls"]==0,"witness result")
        return
    c.need(action=="run" and not root.exists(),"fresh witness")
    root.mkdir(mode=0o700)
    with patch.object(NativeClock,"__init__",side_effect=AssertionError("unexpected new source decode")):
        z=delivery.deliver_retained(root,src,source,native,x,pp,mm,pt,mt,contract,req["head"],req["producer_assets"],authorize_source=authorize,verify_attempt=verify,batch=req["batch"])
    v,anchor,auth=view(z["seal"])
    c.need(profile.readback(root/"published",anchor,v,authorize=auth)==v,"witness K02 exact reopen")
    (folder/"profile.json").write_bytes(c.canonical(v))
    result=dict(format="audio-kg-batch-sap-witness-result/2",batch=req["batch"],ordinal=req["ordinal"],seal=z["seal"],roles=z["roles"],knowledge_queries=z["knowledge_queries"],rendered=z["render"] is not None,profile_sha256=v["profile_sha256"],technical_evidence=sum(len(d["technical_evidence"]) for d in v["dimensions"].values()),professional_findings=0,plans=0,missing_records=len(v["missing_records"]),listening_references=len(v["listening_references"]),new_decode_calls=0,acceptedClaims=0,final_access=0)
    (folder/"result.json").write_bytes(c.canonical(result))
if __name__=="__main__":
    main(sys.argv[1],P(sys.argv[2]),sys.argv[3],P(os.environ["AUDIO_KG_ATTEMPT_DIR"]))

