"""P09 late P06 evidence-only successor; reuse SAP index and S04 publication.
No provider dispatch, native analysis, canonical role promotion or rights grant.
"""
import copy,json,pathlib,shutil,tempfile
import sap
import sap_v2_contract as c
import pipeline_v2_trial_budget as b
import pipeline_v2_semantic_manual as manual
import p09_semantic_reservation as reservation
import s03_indexed_successor as s03
import s04_publication as pub
P=pathlib.Path

def consume(db,arm,anchor,child,child_sha,bundle,request_sha,response,response_sha,*args,
            read_blob,admit_arm,admit_child,verify_prepare,verify_terminal,authorize_import,**opts):
    binding=reservation.bind(db,arm,anchor,child,child_sha,bundle,request_sha,*args,
        read_blob=read_blob,admit_arm=admit_arm,admit_child=admit_child,verify_prepare=verify_prepare,**opts)
    ident=b.sha(c.canonical(binding))
    row=db.execute("SELECT receipt,body,state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(anchor,ident)).fetchone()
    c.need(row is not None and row[2]=="DONE" and row[3] is not None,"P09 late semantic not DONE")
    rh,raw,_,term=row;rr=json.loads(raw);tt=json.loads(term)
    c.need(b.sha(raw)==rh and rr["arm_sha256"]==anchor and rr["child_sha256"]==child_sha and rr["identity_sha256"]==ident and rr["stage"]=="semantic","P09 late reservation binding")
    c.need(tt["reservation_sha256"]==rh and tt["state"]==tt["requested_state"]=="DONE" and tt["observed"] is not None and all(b.budget(tt["observed"])[k]<=rr["reserved"][k] for k in b.KEYS),"P09 late terminal binding")
    c.need(callable(verify_terminal) and verify_terminal(term) is True,"P09 late terminal authority")
    ev=read_blob(tt["evidence_sha256"])
    expected=c.canonical(dict(format="audio-kg-p09-semantic-return/1",binding_sha256=ident,request_sha256=request_sha,response_sha256=response_sha))
    c.need(ev==expected and b.sha(ev)==tt["evidence_sha256"] and b.sha(response)==response_sha and len(response)<=tt["observed"]["output_bytes"],"P09 late response evidence")
    data,roles=manual.evidence_payloads(bundle,response,request_sha,response_sha,*args,authorize_import=authorize_import,**opts)
    return dict(binding=binding,reservation_sha256=rh,terminal_sha256=b.sha(term),response_sha256=response_sha,roles=roles,acceptedClaims=0),data

def projection(parent,seal,producer,result,data,*,authorize_parent):
    parent=P(parent)
    c.need(callable(authorize_parent) and authorize_parent(parent,seal) is True,"P09 late parent authority")
    bid=sap.verify(parent,expected_seal=seal)
    c.need(sap.read_json(parent/"seal.json")["format"]=="audio-kg-sap-seal/2","P09 late parent v2")
    old=s03.parent_snapshot(parent);p=old["package"][0]
    snap=c.load_snapshot(data["p06-snapshot"]);bp=sap.read_json(parent/"evidence/build-plan.json")
    c.need(p["status"]=="PARTIAL" and p["content_sha256"]==snap["source_sha256"]==result["binding"]["source_sha256"] and all(p[k]==v for k,v in snap["clock"].items()) and p["decode_recipe_sha256"]==snap["recipe_sha256"],"P09 late parent source clock")
    c.need(bp["input_pins"]["native_clock"]["recipe_sha256"]==snap["recipe_sha256"] and b.sha(c.canonical(bp["input_pins"]["native_clock"]))==snap["evidence"]["source-clock"]["sha256"],"P09 late parent prepare evidence")
    pm=json.loads(producer)
    c.need(c.canonical(pm)==producer and set(pm)=={"format","head","assets","acceptedClaims"} and pm["format"]=="audio-kg-p09-semantic-producer/1" and pm["acceptedClaims"]==0 and len(pm["head"])==40 and all(x in "0123456789abcdef" for x in pm["head"]) and pm["assets"] and all(c.pin(h) for h in pm["assets"].values()),"P09 late producer")
    c.need(all(v["status"]=="UNKNOWN" for v in old["rights"]),"P09 late no rights grant")
    record=dict(format="audio-kg-p09-semantic-late-binding/1",parent_build_id=bid,parent_seal_sha256=seal,**result,
        preserved_assets={v["id"]:v["sha256"] for v in old["artifact"] if v["id"]!="build-plan"},preserved_parts=[v["id"] for v in old["part"]],evidence_sha256={k:b.sha(v) for k,v in sorted(data.items())})
    raw=c.canonical(record);h=b.sha(raw);pid="p09-semantic-"+h[:24]
    bp["producer_head"]=pm["head"];bp["producer_manifest_sha256"]=b.sha(producer)
    bp["input_pins"].update(p09_semantic_parent_build=bid,p09_semantic_parent_seal=seal,p09_semantic_late_binding=h)
    bp["methods"]["p09-semantic-late"]=b.sha(c.canonical({"format":record["format"],"scope":"EVIDENCE_ONLY"}))
    plan=c.canonical(bp)
    comps={v["key"]:dict(status=v["status"],reason=v["reason"],artifacts=[]) for v in old["component"]}
    for v in old["component_artifact"]:comps[v["component_key"]]["artifacts"].append(v["artifact_id"])
    arts=[copy.deepcopy(v["descriptor_json"]) for v in old["artifact"]];pr=[copy.deepcopy(v["descriptor_json"]) for v in old["provenance"]]
    sums=dict(package=s03._summary(p),components={v["key"]:s03._summary(v) for v in old["component"]},artifacts={v["id"]:s03._summary(v) for v in old["artifact"]})
    pr.append(dict(id=pid,method="P09 late P06 evidence only",producer_manifest_sha256=b.sha(producer),model_checkpoint_sha256=None,config_sha256=h,input_sha256=[seal,result["terminal_sha256"],result["response_sha256"]],historical_stage=None,external_receipt_sha256=None))
    out={"evidence/build-plan.json":plan}
    for a in arts:
        if a["id"]=="build-plan":a.update(sha256=b.sha(plan),bytes=len(plan),provenance_id=pid)
    for k,v in sorted(dict(data,**{"p09-semantic-binding":raw,"p09-semantic-producer":producer}).items()):
        path="evidence/"+k+".json"
        c.need(k not in {a["id"] for a in arts} and path not in {a["path"] for a in arts},"P09 late evidence collision")
        out[path]=v;arts.append(dict(id=k,path=path,sha256=b.sha(v),bytes=len(v),media_type="application/json",provenance_id=pid,waveform=None))
        comps["evidence"]["artifacts"].append(k);sums["artifacts"][k]=dict(summary_md=path,summary_json={})
    comps["evidence"].update(status="PARTIAL",reason="Native and late candidate evidence")
    sums["components"]["evidence"]=dict(summary_md="Native and late candidate evidence",summary_json={})
    sums["package"]["summary_json"]["p09_semantic_late"]=dict(binding_sha256=h,parent_build_id=bid,parent_seal_sha256=seal,roles=result["roles"],scope="EVIDENCE_ONLY",acceptedClaims=0)
    sums["package"]["summary_md"]="Private immutable successor; P06 candidate evidence only"
    desc=dict(format=p["format"],source=bp["source"],timeline=bp["timeline"],build=dict(id="0"*64,status="PARTIAL",producer_head=pm["head"],producer_manifest_sha256=b.sha(producer),plan_sha256=b.sha(plan),profile_sha256=p["profile_sha256"]),rights={v["usage"]:dict(status=v["status"],receipt_sha256=v["receipt_sha256"]) for v in old["rights"]},components=comps,provenance=pr,artifacts=arts,acceptedClaims=0)
    return desc,sums,old["part"],out,record

def readback(parent,seal,dest,contract,producer,*,authorize_parent,consume_current):
    parent,dest,contract=map(P,(parent,dest,contract))
    result,data=consume_current()
    desc,sums,parts,out,record=projection(parent,seal,producer,result,data,authorize_parent=authorize_parent)
    for a in desc["artifacts"]:
        f=sap.safe(dest,a["path"]);c.need(f.stat().st_size==a["bytes"] and c.file_sha(f)==a["sha256"],"P09 late successor bytes")
    c.need(sap.inventory(dest)-{"seal.json"}=={a["path"] for a in desc["artifacts"]}|{"manifest.sqlite","manifest.md"},"P09 late inventory")
    with tempfile.TemporaryDirectory(prefix="p09-late-expected-") as td:
        q=P(td);shutil.copyfile(parent/"metadata.json",q/"metadata.json");bid=sap.index(q,desc,sums,parts,contract)
        c.need(s03.parent_snapshot(q)==s03.parent_snapshot(dest),"P09 late successor index")
    c.need((dest/"manifest.md").read_bytes()==c.render_indexed_manifest(dest,None),"P09 late Markdown")
    return dict(build_id=bid,manifest_sqlite_sha256=c.file_sha(dest/"manifest.sqlite"),manifest_md_sha256=c.file_sha(dest/"manifest.md"))

def stage(parent,seal,dest,source,native,contract,producer,*,authorize_parent,consume_current):
    parent,dest,contract=map(P,(parent,dest,contract))
    c.need(dest.is_dir() and not dest.is_symlink() and not list(dest.iterdir()) and dest.resolve()!=parent.resolve() and parent.resolve() not in dest.resolve().parents,"P09 late fresh stage")
    result,data=consume_current()
    desc,sums,parts,out,record=projection(parent,seal,producer,result,data,authorize_parent=authorize_parent)
    for a in desc["artifacts"]:
        path=a["path"];f=dest/path;f.parent.mkdir(parents=True,exist_ok=True)
        if path in out:f.write_bytes(out[path])
        else:shutil.copyfile(sap.safe(parent,path),f)
    sap.validate(dest,desc,sums,parts,contract,source_path=P(source),source_clock=native)
    sap.index(dest,desc,sums,parts,contract)
    (dest/"manifest.md").write_bytes(c.render_indexed_manifest(dest,None))
    return readback(parent,seal,dest,contract,producer,authorize_parent=authorize_parent,consume_current=consume_current)
