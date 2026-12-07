"""D01 task-specific candidate and rights-qualified manifests from sealed SAP.

Metadata-only manifests; no training, export or grant. The caller supplies
current source and independent label authority and rights receipt resolver.
"""
import json,base64
from pathlib import Path
import sap
import s04_final_evidence as final

PURPOSES={"TRAINING","EVALUATION"}
TASKS={"pitch":"F0","notes":"NOTE","beats":"RHYTHM","chords":"HARMONY","sections":"STRUCTURE","timbre":"TIMBRE","acoustic":"ACOUSTIC","activity":"ACTIVITY","lyrics":"LYRIC_ASR","review":"SEMANTIC_REVIEW","adaptation":"CREATIVE_PLAN","s03-intervals":"AUDIO_SEGMENT"}
def identity(row):return sap.digest(sap.canonical(row))

def build(root,members,*,purpose,authorize,resolve_group,resolve_label,resolve_rights):
    sap.need(purpose in PURPOSES and isinstance(members,list) and 1<=len(members)<=50,"D01 scope")
    sap.need(all(callable(x) for x in (authorize,resolve_group,resolve_label,resolve_rights)),"D01 authority callbacks")
    sap.need(len({m["source_sha256"] for m in members})==len(members),"D01 duplicate source")
    candidates=[];eligible=[];excluded=[];missing=[];groups={}
    for m in sorted(members,key=lambda x:x["source_sha256"]):
        sap.need(set(m)=={"source_sha256","build_id","seal_sha256"},"D01 member fields")
        s,b,h=(m[k] for k in ("source_sha256","build_id","seal_sha256"))
        pkg=Path(root)/s/b
        final.open_result(pkg,s,b,h,authorize=authorize)
        group=resolve_group(s)
        sap.need(isinstance(group,dict) and set(group)=={"source_sha256","work_family","receipt_sha256"} and group["source_sha256"]==s and (group["work_family"] is None or isinstance(group["work_family"],str) and group["work_family"]) and (group["receipt_sha256"] is None or sap.pin(group["receipt_sha256"])),"D01 group")
        sap.need(group["work_family"] is None or group["receipt_sha256"] is not None,"D01 group evidence")
        groups[s]=group
        plan=sap.read_json(pkg/"evidence/p08-plan.json");quality=sap.read_json(pkg/"quality.json")
        native=sap.read_json(pkg/"evidence/build-plan.json")["input_pins"]["native_clock"]
        sap.need(native["source_sha256"]==s and quality["source_sha256"]==s,"D01 source clock")
        archive=sap.read_json(pkg/"evidence/p08-originals.json")["objects"]
        observations={x["id"]:x for x in plan["observations"]}
        db=sap.ro(pkg/"manifest.sqlite")
        try:
            arts={i:(p,h0) for i,p,h0 in db.execute("SELECT id,path,sha256 FROM artifact")}
            rights={u:state for u,state in db.execute("SELECT usage,status FROM rights")}
            parts={i:(a,json.loads(l),lo,hi,state) for i,a,l,lo,hi,state in db.execute("SELECT id,artifact_id,locator_json,start_frame,end_frame,state FROM part")}
        finally:db.close()
        def blob(a):
            p,h0=arts[a];raw=sap.safe(pkg,p).read_bytes();sap.need(sap.digest(raw)==h0,"D01 artifact hash");return raw
        def original(h0):
            raw=base64.b64decode(archive[h0],validate=True);sap.need(sap.digest(raw)==h0,"D01 original hash");return raw
        def add(task,aid,part,interval,label_state,raw_pins,receipt_pins,locator):
            sap.need(interval is None or 0<=interval[0]<interval[1]<=native["timeline"]["frame_count"],"D01 interval")
            row=dict(member=m,task=task,purpose=purpose,group=group,clock=native["timeline"],interval=interval,artifact_id=aid,artifact_sha256=arts[aid][1],part_id=part,locator=locator,label_state=label_state,raw_sha256=raw_pins,provenance_sha256=receipt_pins,package_rights=rights,acceptedClaims=0)
            ident=identity(row);row=dict(row,id=ident)
            candidates.append(row)
            label=resolve_label(row);rights_receipt=resolve_rights(row)
            reasons=[]
            if group["work_family"] is None or not group["receipt_sha256"]:reasons.append("WORK_FAMILY_UNVERIFIED")
            # A label resolver is not a grant. Both independently bound
            # receipt types must be supplied and scope-checked by the caller.
            if not isinstance(label,dict) or set(label)!={"candidate_id","source_sha256","purpose","state","receipt_sha256"} or label.get("candidate_id")!=ident or label.get("source_sha256")!=s or label.get("purpose")!=purpose or label.get("state")!="INDEPENDENT_VERIFIED" or not sap.pin(label.get("receipt_sha256")):reasons.append("INDEPENDENT_LABEL_UNVERIFIED")
            if not isinstance(rights_receipt,dict) or set(rights_receipt)!={"candidate_id","source_sha256","purpose","source_permission","label_permission","receipt_sha256"} or rights_receipt.get("candidate_id")!=ident or rights_receipt.get("source_sha256")!=s or rights_receipt.get("purpose")!=purpose or rights_receipt.get("source_permission")!="ALLOWED" or rights_receipt.get("label_permission")!="ALLOWED" or not sap.pin(rights_receipt.get("receipt_sha256")):reasons.append("CURRENT_SOURCE_LABEL_RIGHTS_UNVERIFIED")
            # No external receipt overrides immutable package permissions.
            # Current v2 S04 delivery has UNKNOWN rights; no promotion.
            if rights.get("training" if purpose=="TRAINING" else "evaluation")!="ALLOWED":reasons.append("PACKAGE_PURPOSE_RIGHTS_NOT_ALLOWED")
            if reasons:excluded.append(dict(id=ident,reasons=reasons))
            else:eligible.append(dict(id=ident,label_receipt_sha256=label["receipt_sha256"],rights_receipt_sha256=rights_receipt["receipt_sha256"],group_receipt_sha256=group["receipt_sha256"]))
        for role,task in TASKS.items():
            if role=="s03-intervals":
                if role not in arts:missing.append(dict(source_sha256=s,task=task,reason="NO_INTERVAL_ASSET"));continue
                for line in blob(role).splitlines():
                    x=json.loads(line);i=x["id"];a,l,lo,hi,state=parts[i]
                    sap.need(a==role and l=={"kind":"record","id":i} and [lo,hi]==[x["start_frame"],x["end_frame"]],"D01 segment index")
                    add(task,role,i,[lo,hi],state,[native["decoded_pcm_sha256"]],[arts["s03-relations"][1]],l)
                continue
            rr=quality["roles"].get(role)
            if role in ("review","adaptation") and quality.get("historical_text"):
                ht=plan["historical_text"];obs=observations[ht[role+"_id"]];h0=obs["payload_sha256"];original(h0);original(obs["receipt_sha256"])
                add(task,"p08-originals",None,None,"RETAINED_TEXT_CANDIDATE",[h0],[obs["receipt_sha256"]],dict(kind="archive",pointer="/objects/"+h0));continue
            if role not in arts or not rr or rr["status"] in ("FAILED","NOT_RUN"):
                missing.append(dict(source_sha256=s,task=task,reason=rr["reason"] if rr else "NOT_AVAILABLE"));continue
            blob(role)
            selected=plan["selected"].get(role,[])
            if role in ("acoustic","pitch","timbre"):
                selected=[oid for oid in plan["numeric"] if observations[oid]["role"]==role]
                sap.need(all(oid in quality["numeric_quality"] for oid in selected),"D01 numeric quality evidence")
            if not selected:
                missing.append(dict(source_sha256=s,task=task,reason="NO_SELECTED_OBSERVATION"));continue
            for oid in selected:
                obs=observations[oid];h0=obs["payload_sha256"];original(h0);original(obs["receipt_sha256"])
                add(task,role,None,obs["interval"],"CANDIDATE" if role not in ("acoustic","pitch","timbre") else "MEASURED_SCOPE",[h0],[obs["receipt_sha256"]],dict(kind="numeric_observation" if role in ("acoustic","pitch","timbre") else "selected_observation",id=oid))
        sap.need(authorize(s,b,h) is True,"D01 current authority")
    sap.need(len(candidates)==len({x["id"] for x in candidates}) and len(candidates)==len(eligible)+len(excluded),"D01 partition")
    body=dict(format="audio-kg-d01-task-manifests/1",purpose=purpose,source_count=len(members),groups=groups,candidates=candidates,eligible=eligible,excluded=excluded,missing=missing,training_executed=False,export_executed=False,acceptedClaims=0)
    return dict(body,manifest_sha256=identity(body))

def readback(root,members,manifest,**kw):
    actual=build(root,members,**kw);sap.need(actual==manifest,"D01 manifest drift");return actual
