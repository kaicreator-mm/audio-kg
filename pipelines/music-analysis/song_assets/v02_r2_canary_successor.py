"""E01 single validated v2 response private successor, using shared C02 assembly."""
import json
from pathlib import Path
import sap
import s03_indexed_successor as s03
from v02_r2_semantic_successor import rows,scope,assemble_projection,publish_projection
from v02_r2_drive_exchange import inspect_return
from v02_r2_prompt_compiler import inventory_ids
from v02_r2_evidence_pack import decode
from v02_r2_knowledge_context import canonical,sha,require

def prepare_single(*,parent,parent_seal,source,native,candidate,public,private_alias,new_raw,terminal_raw,
                   permission_raw,permission_sha256,authorize,producer):
    require(sha(permission_raw)==permission_sha256 and callable(authorize) and authorize(permission_sha256,permission_raw) is True,"current import authority")
    a=json.loads(permission_raw);require(canonical(a)==permission_raw and a["format"]=="audio-kg-r2-private-semantic-import/1"
        and a["status"]=="APPROVED_CURRENT" and a["purpose"]=="PRIVATE_SAP_K02_CANDIDATE_CONSUMPTION"
        and a["retention"]=="PRIVATE_PROJECT_EVIDENCE_PENDING_OWNER_REMOVAL" and a["role"]=="PROVIDER_CANDIDATE_ONLY"
        and a["publication"] is False and a["training"] is False and a["derivative_execution"] is False
        and a["acceptedClaims"]==0 and a["parent_seal_sha256"]==parent_seal,"permission scope")
    parent=Path(parent);source=Path(source)
    bid=sap.verify(parent,expected_seal=parent_seal);old=s03.parent_snapshot(parent);p=old["package"][0]
    bp=sap.read_json(parent/"evidence/build-plan.json");clock=bp["timeline"];h=p["content_sha256"]
    require(a["parent_build_id"]==bid and a["source_sha256"]==h==native.receipt["source_sha256"]==candidate["source_sha256"]
        and a["source_bytes"]==p["source_bytes"]==source.stat().st_size and a["drive_id"] and a["drive_association"]=="DRIVE_SHA256_AND_SIZE"
        and native.verify(source,{"source":bp["source"],"timeline":clock},bp),"parent/source binding")
    require(all(v["status"]=="UNKNOWN" for v in old["rights"]),"no rights promotion")
    require(a["new_response_sha256"]==sha(new_raw) and a["candidate_sha256"]==sha(canonical(candidate))
        and a["request_sha256"]==candidate["request_sha256"] and a["terminal_sha256"]==sha(terminal_raw),"return permission pins")
    t=json.loads(terminal_raw);require(t["state"]=="SUCCESS" and t["response_sha256"]==sha(new_raw) and t["ordinal"]==a["ordinal"],"terminal not successful")
    require(set(public)=={x["name"] for x in candidate["files"]} and all(len(public[x["name"]])==x["bytes"] and sha(public[x["name"]])==x["sha256"] for x in candidate["files"]),"candidate file pins")
    require(sha(canonical(private_alias))==candidate["private_alias_sha256"] and candidate["anchor"]["clock"]==clock,"alias/clock pin")
    inv=json.loads(public["11_EVIDENCE_INVENTORY.json"]);fresh=inspect_return(candidate,inv,new_raw,expected_response_sha256=a["new_response_sha256"])
    require(fresh["disposition"]=="CANDIDATE_ONLY" and json.loads(new_raw)["status"]!="BLOCKED_SOURCE_ACCESS" and t["inspection_sha256"]==sha(canonical(fresh)),"new return scope")
    # Resolve all exact evidence IDs against this package. The compact decoder verifies alias geometry.
    e=json.loads(public["01_EVIDENCE.json"]);timeline=decode(json.loads(public["02_TIMELINE_COMPACT.json"]),private_alias)
    require(timeline["clock"]==clock and e["identity"]["source_sha256"]==h,"evidence source")
    locations={**e["summary"],**{x["id"]:x for x in e["windows"]}}
    original={x["id"]:x for rr in timeline["event_streams"].values() for x in rr}
    original.update({x["id"]:x for x in timeline["interval_candidates"]})
    require(set(private_alias["aliases"].values())==set(original),"alias set")
    locations.update({k:original[v] for k,v in private_alias["aliases"].items()})
    ac=json.loads(public["06_MEASURED_ACOUSTICS.json"])
    for k in inv["reference_groups"]["06_MEASURED_ACOUSTICS.json"]:
        if k.startswith("ACOUSTICS:window:"):locations[k]=ac["one_second_windows"][int(k.split(":")[-1])]
        else:locations[k]=ac[k.split(":",1)[1]]
    require(set(locations)==set(inventory_ids(inv)),"exact evidence resolution")
    z=json.loads(new_raw);records=[]
    for kind,ptr,val in rows(z):
        refs=val.get("evidence_ids",[]);require(set(refs)<=set(locations),"reference missing")
        records.append({"id":"r2-sem-"+sha(canonical([h,sha(new_raw),ptr]))[:48],"lane":"v2","kind":kind,"response_sha256":sha(new_raw),"origin":"ORIGINAL_V2_CANDIDATE","pointer":ptr,"native_interval":scope(clock,val),"evidence_ids":refs,"state":"CANDIDATE","acceptedClaims":0})
    require(len(records)==len({x["id"] for x in records}),"duplicate semantic part")
    projection={"format":"audio-kg-r2-private-semantic-candidates/1","source_sha256":h,"clock":clock,"parent_build_id":bid,"parent_seal_sha256":parent_seal,
        "permission_sha256":permission_sha256,"new_response_sha256":sha(new_raw),"v2":z,"records":records,"new_inventory":inv,"new_inspection":fresh["inspection"],
        "candidate_sha256":sha(canonical(candidate)),"terminal_sha256":sha(terminal_raw),"independent_accuracy":"NOT_ASSESSED","acceptedClaims":0}
    # Embed the verified evidence and reference map in the private successor for future lookup.
    extras=[("r2-evidence-"+k.split("_",1)[0],"evidence/r2-input-"+k,v) for k,v in public.items() if k.endswith(".json")]
    extras.extend([("r2-private-alias","evidence/r2-private-alias.json",canonical(private_alias)),("r2-request-candidate","evidence/r2-request-candidate.json",canonical(candidate)),("r2-terminal","evidence/r2-terminal.json",terminal_raw)])
    return assemble_projection(old,bp,projection,permission_raw,producer,new_raw,extra_evidence=extras)

def publish_single(*,parent,stage,destination,contract,source,native,**kw):
    prepared=prepare_single(parent=parent,source=source,native=native,**kw)
    return publish_projection(parent=parent,stage=stage,destination=destination,contract=contract,source=source,native=native,prepared=prepared,parent_seal=kw["parent_seal"],new_raw=kw["new_raw"])
