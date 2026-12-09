"""C04 private Drive Web exchange: exact manifest, serialized local reservation,
return isolation. No provider client, no upload, no grant. A trusted controller
must own the unique persistent ledger for a frozen batch, current permission
resolver and current Drive readback. Never create a replacement empty ledger
for an existing batch or automatically retry an uncertain external effect.
"""
import hashlib,json
from pathlib import Path
from v02_r2_drive_admission import check_batch,match_source,canonical,sha,require,hexn
from v02_r2_prompt_compiler import inventory_ids,FILES
from v02_r2_semantic_exchange import inspect,migrate_legacy,schema
import v02_durable_job as durable

COMPILED={"10_RESPONSE_SCHEMA.json","11_EVIDENCE_INVENTORY.json","12_PROMPT.txt"}
def pins(files):
    return [{"name":k,"bytes":len(v),"sha256":sha(v)} for k,v in sorted(files.items())]
def bind_request(pack,compiled,*,expected_compiled_sha256,expected_index_sha256):
    """Bind exact accepted B03/B04 artifacts, never provider-supplied metadata."""
    i=pack["index"];a=compiled["request"];anchor=a["anchor"]
    require(sha(canonical(i))==expected_index_sha256 and sha(canonical(a))==expected_compiled_sha256,"trusted compiler/index pin")
    require(i["format"]=="audio-kg-r2-evidence-pack/1" and a["format"]=="audio-kg-r2-compiled-request/1","formats")
    require(all(x["dispatch_authorized"] is False and x["canonical_import"] is False and x["acceptedClaims"]==0 for x in (i,a)),"candidate scope")
    require(sha(canonical(anchor))==a["request_sha256"] and anchor["pack_index_sha256"]==expected_index_sha256
        and anchor["source_sha256"]==i["source_sha256"] and anchor["clock"]==i["clock"]
        and anchor["private_alias_sha256"]==i["private_alias_sha256"]==sha(canonical(pack["private_alias"])),"anchor binding")
    require(set(pack["files"])==FILES and set(compiled["files"])==COMPILED
        and i["files"]==pins(pack["files"]) and a["files"]==pins(compiled["files"]),"file pins")
    f=compiled["files"];inv=json.loads(f["11_EVIDENCE_INVENTORY.json"])
    require(anchor["inventory_sha256"]==sha(f["11_EVIDENCE_INVENTORY.json"]) and inv["source_sha256"]==i["source_sha256"]
        and inv["pack_index_sha256"]==expected_index_sha256,"inventory binding")
    require(set(pack["private_alias"]["aliases"])<=set(inventory_ids(inv)),"alias inventory")
    require(f["10_RESPONSE_SCHEMA.json"]==canonical(schema(anchor["task_id"],anchor["source_sha256"],a["request_sha256"],anchor["clock"]))
        and sha(f["10_RESPONSE_SCHEMA.json"])==a["response_schema_sha256"] and sha(f["12_PROMPT.txt"])==a["prompt_sha256"],"schema/prompt pins")
    public=pack["files"]|{"09_EVIDENCE_PACK_INDEX.json":canonical(i)}|f
    return {"format":"audio-kg-r2-drive-exchange-candidate/1","source_sha256":i["source_sha256"],"anchor":anchor,
        "request_sha256":a["request_sha256"],"compiled_sha256":expected_compiled_sha256,
        "pack_index_sha256":expected_index_sha256,"files":pins(public),"private_alias_sha256":i["private_alias_sha256"],
        "dispatch_authorized":False,"canonical_import":False,"acceptedClaims":0},public

def drive_association(raw,observed):
    # Drive SHA is optional; when absent report MD5+size association only.
    require(isinstance(observed.get("id"),str) and observed["id"],"Drive file ID")
    return match_source({"drive_id":observed["id"],"bytes":len(raw),"sha256":sha(raw),
        "md5":hashlib.md5(raw).hexdigest()},observed)

def transport_readback(candidate,public,observed,*,folder_id):
    require(isinstance(folder_id,str) and folder_id,"folder ID")
    require(pins(public)==candidate["files"] and set(observed)==set(public),"transport inventory")
    result={};ids=set()
    for k,raw in public.items():
        x=observed[k]
        require(x.get("name")==k and x.get("parents")==[folder_id] and x.get("id") not in ids,"Drive object binding")
        result[k]=drive_association(raw,x)|{"id":x["id"]};ids.add(x["id"])
    return {"folder_id":folder_id,"objects":result,"candidate_sha256":sha(canonical(candidate)),
            "dispatch_authorized":False}

def condition_gate(anchor,z):
    if anchor["audio_availability"]=="UNAVAILABLE" and z["status"]!="BLOCKED_SOURCE_ACCESS":
        return "QUARANTINE_AUDIO_CONDITION_CONFLICT"
    if anchor["instrumental_state"]=="VERIFIED_INSTRUMENTAL" and z["status"]!="BLOCKED_SOURCE_ACCESS":
        if z["lyrics"] or any(z["dimensions"][k]["status"]!="NOT_APPLICABLE" for k in ("lyrics","lyric_melody")):
            return "QUARANTINE_INSTRUMENTAL_CONFLICT"
    return "CANDIDATE_ONLY"

def inspect_return(candidate,inventory,raw,*,expected_response_sha256):
    anchor=candidate["anchor"]
    require(sha(canonical(inventory))==anchor["inventory_sha256"],"return inventory pin")
    q=inspect(raw,task_id=anchor["task_id"],source_sha=anchor["source_sha256"],request_sha=candidate["request_sha256"],
        clock=anchor["clock"],evidence_ids=inventory_ids(inventory),expected_sha=expected_response_sha256,max_bytes=anchor["max_response_bytes"])
    z=json.loads(raw)
    return {"response_sha256":expected_response_sha256,"inspection":q,"disposition":condition_gate(anchor,z),
        "canonical_import":False,"acceptedClaims":0,"provider_attestation":"NOT_VERIFIED"}

def ledger_state(root,plan_sha):
    durable.private(root);z=durable.read(root/"ledger.json")
    require(z["format"]=="audio-kg-r2-web-attempt-ledger/1" and z["plan_sha256"]==plan_sha
        and isinstance(z["rows"],list),"ledger identity")
    return z

def reserve(root,*,candidate,transport,plan_raw,plan_sha256,permission_sha256,resolve_permission,
            observed_sources,attempt_id,phase):
    """One durable reservation before handoff. Caller owns unique persistent root.
    A02 admission uses complete ledger. No automatic external execution."""
    root=Path(root);durable.private(root)
    with durable.lease(root):
        z=ledger_state(root,plan_sha256)
        plan=json.loads(plan_raw);a=[x for x in plan["attempts"] if x["id"]==attempt_id]
        require(len(a)==1,"attempt identity");a=a[0]
        member=next(x for x in plan["members"] if x["ordinal"]==a["ordinal"])
        require(member["source"]["sha256"]==candidate["source_sha256"] and a.get("compiled_sha256")==candidate["compiled_sha256"]
            and a.get("candidate_sha256")==sha(canonical(candidate)) and a.get("transport_sha256")==sha(canonical(transport))
            and transport["candidate_sha256"]==a["candidate_sha256"],"approved exact request")
        require(candidate["anchor"]["audio_availability"]!="UNAVAILABLE","source unavailable")
        check=check_batch(plan_raw,plan_sha256=plan_sha256,approved_permission_sha256=permission_sha256,
            resolve_permission=resolve_permission,observed_sources=observed_sources,attempt_ledger=z["rows"],proposed_ids=[attempt_id],phase=phase)
        row={"id":attempt_id,"state":"IN_FLIGHT","plan_sha256":plan_sha256,
             "permission_sha256":permission_sha256,"candidate_sha256":a["candidate_sha256"],
             "transport_sha256":a["transport_sha256"],"folder_id":transport["folder_id"],
             "request_sha256":candidate["request_sha256"],
             "reserved_cost_minor":a.get("reserved_cost_minor") if plan["cost_policy"]=="FIXED_APPROVED_LIMIT" else None}
        z["rows"].append(row);durable.atomic(root/"ledger.json",z)
        require(ledger_state(root,plan_sha256)==z,"reservation readback")
        return {"reservation":row,"budget":check,"handoff":"RESERVED_USER_WEB_ONLY",
                "dispatch_authorized":False}

def check_cost(row,cost):
    limit=row["reserved_cost_minor"]
    require((limit is None and cost is None) or (type(cost) is int and cost>=0 and (limit is None or cost<=limit)),"return cost unresolved/exceeds reservation")

def close_attempt(root,*,plan_sha256,attempt_id,state,reason,actual_cost_minor=None):
    """Controller records a known terminal failure/timeout, never retries."""
    require(state in ("FAILED","TIMEOUT","BLOCKED_AFTER_START") and isinstance(reason,str) and reason.strip(),"terminal failure")
    root=Path(root);durable.private(root)
    with durable.lease(root):
        z=ledger_state(root,plan_sha256);rows=[r for r in z["rows"] if r["id"]==attempt_id]
        require(len(rows)==1 and rows[0]["state"]=="IN_FLIGHT","attempt not active")
        row=rows[0];check_cost(row,actual_cost_minor)
        row.update(state=state,reason=reason,actual_cost_minor=actual_cost_minor)
        durable.atomic(root/"ledger.json",z);require(ledger_state(root,plan_sha256)==z,"terminal readback")
        return dict(row)

def record_return(root,*,candidate,inventory,plan_sha256,attempt_id,raw,response_sha256,
                  observed_return,actual_cost_minor=None):
    """Store immutable private return bytes, never overwrite first result.
    Duplicate and late returns stay isolated. Invalid first response consumes
    the attempt. No automatic retry or SAP import. Cost resolved by controller."""
    root=Path(root);durable.private(root)
    require(sha(raw)==response_sha256 and len(raw)<=candidate["anchor"]["max_response_bytes"],"return bytes pin/bound")
    with durable.lease(root):
        z=ledger_state(root,plan_sha256);rows=[r for r in z["rows"] if r["id"]==attempt_id]
        require(len(rows)==1 and rows[0]["candidate_sha256"]==sha(canonical(candidate)),"return reservation binding")
        row=rows[0]
        require(observed_return.get("name")=="GEMINI_RESULT.json" and observed_return.get("parents")==[row["folder_id"]],"response Drive folder/name")
        association=drive_association(raw,observed_return)
        if row["state"]=="IN_FLIGHT":check_cost(row,actual_cost_minor)
        rid=sha(canonical([plan_sha256,attempt_id,response_sha256]))
        folder=root/"returns"
        if not folder.exists():folder.mkdir(mode=0o700);durable.syncdir(root)
        durable.private(folder)
        marker=folder/(sha(canonical([plan_sha256,attempt_id]))+".first")
        # Freeze the first observed response digest *before* writing bytes.
        # A crash before bytes publication requires exact same-byte replay.
        if row["state"]=="IN_FLIGHT":
            if marker.exists():first=durable.read(marker)
            else:
                first={"response_sha256":response_sha256,"drive_id":observed_return["id"]}
                durable.atomic(marker,first)
        p=folder/(rid+".json")
        if p.exists():require(p.is_file() and not p.is_symlink() and p.read_bytes()==raw,"immutable response drift")
        else:
            # Unique file, fsync before ledger update. On crash, replay same bytes.
            import os,tempfile
            fd,tmp=tempfile.mkstemp(prefix=".return-",dir=folder)
            try:
                with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
                os.link(tmp,p);durable.syncdir(folder)
            finally:os.unlink(tmp)
        if row["state"]!="IN_FLIGHT":
            return {"disposition":"DUPLICATE_ISOLATED" if row.get("response_sha256")==response_sha256 else "LATE_ISOLATED","response_sha256":response_sha256,"canonical_import":False}
        if first!={"response_sha256":response_sha256,"drive_id":observed_return["id"]}:
            return {"disposition":"LATE_ISOLATED","response_sha256":response_sha256,"canonical_import":False}
        try:report=inspect_return(candidate,inventory,raw,expected_response_sha256=response_sha256)
        except (ValueError,KeyError,TypeError):report={"disposition":"QUARANTINE_INVALID_RETURN","response_sha256":response_sha256,"canonical_import":False}
        terminal="FAILED"
        if report["disposition"]=="CANDIDATE_ONLY":
            terminal="BLOCKED_AFTER_START" if json.loads(raw)["status"]=="BLOCKED_SOURCE_ACCESS" else "SUCCESS"
        row.update(state=terminal,response_sha256=response_sha256,disposition=report["disposition"],
                   response_drive_id=observed_return["id"],response_association=association["association"],actual_cost_minor=actual_cost_minor)
        durable.atomic(root/"ledger.json",z);require(ledger_state(root,plan_sha256)==z,"return terminal readback")
        return report

def legacy_readback(*,files,manifest_raw,expected_manifest_sha256,response_raw,expected_response_sha256,observed,folder_id,observed_audio):
    """Actual historical user Web handoff, not an original R2 response."""
    require(sha(manifest_raw)==expected_manifest_sha256 and sha(response_raw)==expected_response_sha256,"legacy pins")
    m=json.loads(manifest_raw);require(m["acceptedClaims"]==0 and set(files)=={x["name"] for x in m["files"]}
        and sorted(m["files"],key=lambda x:x["name"])==pins(files),"legacy manifest")
    i=m["pilot"];e=json.loads(files["01_EVIDENCE.json"]);t=json.loads(files["02_TIMELINE.json"])
    require(e["identity"]==i and t["pilot_id"]==i["pilot_id"] and t["clock"]==i["native_clock"],"legacy identity")
    allfiles=files|{"05_INPUT_MANIFEST.json":manifest_raw,"GEMINI_RESULT.json":response_raw}
    candidate={"files":pins(allfiles)}
    dr=transport_readback(candidate,allfiles,observed,folder_id=folder_id)
    source=match_source({"drive_id":i["drive_audio_id"],"bytes":i["source_bytes"],"sha256":i["source_sha256"],"md5":i["source_md5"]},observed_audio)
    ids=list(e["summary"])+[x["id"] for x in e["windows"]]+[x["id"] for rows in t["event_streams"].values() for x in rows]+[x["id"] for x in t["interval_candidates"]]
    result=migrate_legacy(response_raw,files["04_OUTPUT_SCHEMA.json"],task_id=i["pilot_id"],source_sha=i["source_sha256"],
        manifest_sha=expected_manifest_sha256,clock=t["clock"],evidence_ids=ids,expected_sha=expected_response_sha256,
        expected_schema_sha=sha(files["04_OUTPUT_SCHEMA.json"]),max_bytes=100000)
    return {"format":"audio-kg-r2-legacy-drive-readback/1","transport":dr,"source":source,
        "origin":result["origin"],"inspection":result["inspection"],"permission_scope":m["permission_scope"],
        "dispatch_authorized":False,"canonical_import":False,"acceptedClaims":0}
