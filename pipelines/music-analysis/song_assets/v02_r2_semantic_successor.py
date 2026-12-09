"""C02 exact, private semantic evidence successor on existing SAP/K02.
No role availability, rights promotion, derivative execution, or provider call.
Controller resolves current permission and the two C01 source-bound responses.
"""
import copy,json,shutil,pathlib,io
import sap
import sap_v2_contract as c
import s03_indexed_successor as s03
import s04_publication as s04
import k02_corpus_consume as k02
from v02_r2_semantic_exchange import migrate_legacy,MODULES
from v02_r2_drive_exchange import inspect_return
from v02_r2_knowledge_context import sha,canonical,require
P=pathlib.Path

def rows(z):
    for dim,x in z["dimensions"].items():
        for n,v in enumerate(x["findings"]):yield "finding",f"/dimensions/{dim}/findings/{n}",v
    for key in ("sections","lyrics","adaptation","candidate_relations","conflicts"):
        for n,v in enumerate(z[key]):yield key,f"/{key}/{n}",v
    for mod in MODULES:
        for n,v in enumerate(z["feedback"][mod]["items"]):yield "feedback",f"/feedback/{mod}/items/{n}",v

def scope(clock,x):
    iv=x.get("interval_s")
    if iv is None:return None
    lo,hi=(round(v*clock["sample_rate_hz"]) for v in iv)
    require(0<=lo<hi<=clock["frame_count"],"native candidate interval")
    return [lo,hi]

def prepare(*,parent,parent_seal,source,native,legacy_files,legacy_manifest,legacy_raw,candidate,inventory,new_raw,
            permission_raw,permission_sha256,authorize,producer):
    parent=P(parent);source=P(source)
    require(sha(permission_raw)==permission_sha256 and callable(authorize) and authorize(permission_sha256,permission_raw) is True,"current import authority")
    a=json.loads(permission_raw);require(canonical(a)==permission_raw and a["format"]=="audio-kg-r2-private-semantic-import/1"
       and a["status"]=="APPROVED_CURRENT" and a["purpose"]=="PRIVATE_SAP_K02_CANDIDATE_CONSUMPTION"
       and a["retention"]=="PRIVATE_PROJECT_EVIDENCE_PENDING_OWNER_REMOVAL" and a["role"]=="PROVIDER_CANDIDATE_ONLY"
       and a["publication"] is False and a["training"] is False and a["derivative_execution"] is False
       and a["acceptedClaims"]==0 and a["parent_seal_sha256"]==parent_seal,"permission scope")
    bid=sap.verify(parent,expected_seal=parent_seal);old=s03.parent_snapshot(parent);p=old["package"][0]
    bp=sap.read_json(parent/"evidence/build-plan.json");clock=bp["timeline"];h=p["content_sha256"]
    require(a["parent_build_id"]==bid and a["source_sha256"]==h==native.receipt["source_sha256"]==candidate["source_sha256"]
       and a["source_bytes"]==p["source_bytes"]==source.stat().st_size and a["drive_id"] and a["drive_association"]=="DRIVE_SHA256_AND_SIZE"
       and native.verify(source,{"source":bp["source"],"timeline":clock},bp),"parent/source binding")
    require(all(v["status"]=="UNKNOWN" for v in old["rights"]),"no rights promotion")
    require(a["legacy_manifest_sha256"]==sha(legacy_manifest) and a["legacy_response_sha256"]==sha(legacy_raw)
       and a["new_response_sha256"]==sha(new_raw) and a["candidate_sha256"]==sha(canonical(candidate))
       and a["request_sha256"]==candidate["request_sha256"],"return permission pins")
    lm=json.loads(legacy_manifest);e=json.loads(legacy_files["01_EVIDENCE.json"]);t=json.loads(legacy_files["02_TIMELINE.json"])
    require(e["identity"]==lm["pilot"] and e["identity"]["source_sha256"]==h and t["clock"]==clock==candidate["anchor"]["clock"],"legacy source/clock")
    require(set(legacy_files)=={v["name"] for v in lm["files"]}
       and all(v["sha256"]==sha(legacy_files[v["name"]]) and v["bytes"]==len(legacy_files[v["name"]]) for v in lm["files"]),"legacy inputs")
    ids=list(e["summary"])+[x["id"] for x in e["windows"]]+[x["id"] for rr in t["event_streams"].values() for x in rr]+[x["id"] for x in t["interval_candidates"]]
    legacy=migrate_legacy(legacy_raw,legacy_files["04_OUTPUT_SCHEMA.json"],task_id=lm["pilot"]["pilot_id"],source_sha=h,
       manifest_sha=a["legacy_manifest_sha256"],clock=clock,evidence_ids=ids,expected_sha=a["legacy_response_sha256"],
       expected_schema_sha=sha(legacy_files["04_OUTPUT_SCHEMA.json"]),max_bytes=100000)
    fresh=inspect_return(candidate,inventory,new_raw,expected_response_sha256=a["new_response_sha256"])
    require(fresh["disposition"]=="CANDIDATE_ONLY" and json.loads(new_raw)["status"]!="BLOCKED_SOURCE_ACCESS","new return scope")
    # Distinct response namespaces: no cross-version deduplication or truth merge.
    z0=legacy["normalized_candidate"];z1=json.loads(new_raw)
    records=[]
    for lane,z,digest,origin in (("legacy",z0,sha(legacy_raw),legacy["origin"]),("v2",z1,sha(new_raw),"ORIGINAL_V2_CANDIDATE")):
        for kind,ptr,val in rows(z):
            records.append({"id":"r2-sem-"+sha(canonical([h,digest,ptr]))[:48],"lane":lane,"kind":kind,
                "response_sha256":digest,"origin":origin,"pointer":ptr,"native_interval":scope(clock,val),
                "evidence_ids":val.get("evidence_ids",[]),"state":"CANDIDATE","acceptedClaims":0})
    for n,val in enumerate(legacy["unclassified_legacy_feedback"]):
        ptr="/pipeline_feedback/"+str(n)
        records.append({"id":"r2-sem-"+sha(canonical([h,sha(legacy_raw),ptr]))[:48],"lane":"legacy_raw","kind":"legacy_feedback",
          "response_sha256":sha(legacy_raw),"origin":legacy["origin"],"pointer":ptr,"native_interval":scope(clock,val),
          "evidence_ids":val["evidence_ids"],"state":"CANDIDATE","acceptedClaims":0})
    require(len(records)==len({x["id"] for x in records}),"duplicate semantic part")
    projection={"format":"audio-kg-r2-private-semantic-candidates/1","source_sha256":h,"clock":clock,
        "parent_build_id":bid,"parent_seal_sha256":parent_seal,"permission_sha256":permission_sha256,
        "legacy_response_sha256":sha(legacy_raw),"new_response_sha256":sha(new_raw),
        "legacy":z0,"v2":z1,"records":records,"legacy_reference_ids":sorted(set(ids)),
        "new_inventory":inventory,"legacy_inspection":legacy["inspection"],"new_inspection":fresh["inspection"],
        "independent_accuracy":"NOT_ASSESSED","acceptedClaims":0}
    return assemble_projection(old,bp,projection,permission_raw,producer,new_raw,legacy_raw=legacy_raw)

def assemble_projection(old,bp,projection,permission_raw,producer,new_raw,*,legacy_raw=None,extra_evidence=None):
    """Shared SAP descriptor assembly. Called only after source-bound authorization and inspection."""
    p=old["package"][0];clock=bp["timeline"];h=p["content_sha256"]
    bid=projection["parent_build_id"];parent_seal=projection["parent_seal_sha256"]
    permission_sha256=sha(permission_raw);records=projection["records"]
    pm=json.loads(producer);require(canonical(pm)==producer and pm["format"]=="audio-kg-r2-semantic-successor-producer/1"
        and len(pm["head"])==40 and pm["assets"] and all(c.pin(x) for x in pm["assets"].values()),"producer pin")
    proj=canonical(projection);pid="r2-c02-"+sha(proj)[:24]
    bp["producer_head"]=pm["head"];bp["producer_manifest_sha256"]=sha(producer)
    bp["input_pins"].update(r2_c02_parent=bid,r2_c02_parent_seal=parent_seal,r2_c02_permission=permission_sha256,r2_c02_projection=sha(proj))
    recipe=sha(canonical({"format":projection["format"],"scope":"PRIVATE_CANDIDATES_ONLY"}))
    bp["methods"]["r2-c02-semantic-successor"]=recipe
    bp["budgets"]["r2_c02_scope"]="private candidate evidence; no role availability"
    br=c.canonical(bp)
    comps={v["key"]:dict(status=v["status"],reason=v["reason"],artifacts=[]) for v in old["component"]}
    for v in old["component_artifact"]:comps[v["component_key"]]["artifacts"].append(v["artifact_id"])
    arts=[copy.deepcopy(v["descriptor_json"]) for v in old["artifact"]];pr=[copy.deepcopy(v["descriptor_json"]) for v in old["provenance"]]
    parts=copy.deepcopy(old["part"]);sums=dict(package=s03._summary(p),components={v["key"]:s03._summary(v) for v in old["component"]},artifacts={v["id"]:s03._summary(v) for v in old["artifact"]})
    pr.append(dict(id=pid,method="R2 C02 source-bound private candidate projection",producer_manifest_sha256=sha(producer),
        model_checkpoint_sha256=None,config_sha256=recipe,input_sha256=[h,parent_seal,permission_sha256]+([sha(legacy_raw)] if legacy_raw is not None else [])+[sha(new_raw)],historical_stage=None,external_receipt_sha256=None))
    out={"evidence/build-plan.json":br}
    for v in arts:
        if v["id"]=="build-plan":v.update(bytes=len(br),sha256=sha(br),provenance_id=pid)
    def add(aid,path,data,component):
        require(aid not in {v["id"] for v in arts} and path not in {v["path"] for v in arts},"new artifact identity")
        out[path]=data;arts.append(dict(id=aid,path=path,sha256=sha(data),bytes=len(data),media_type="application/json",provenance_id=pid,waveform=None))
        comps[component]["artifacts"].append(aid);comps[component].update(status="PARTIAL",reason="Private source-bound candidates, no independent truth")
        sums["artifacts"][aid]=dict(summary_md=path,summary_json={})
    add("r2-semantic-candidates","evidence/r2-semantic-candidates.json",proj,"semantic")
    if legacy_raw is not None:add("r2-legacy-original","evidence/r2-legacy-original.json",legacy_raw,"evidence")
    add("r2-v2-original","evidence/r2-v2-original.json",new_raw,"evidence")
    add("r2-import-permission","evidence/r2-import-permission.json",permission_raw,"evidence")
    add("r2-producer","evidence/r2-producer.json",producer,"evidence")
    for aid,path,raw in (extra_evidence or []):add(aid,path,raw,"evidence")
    for n,r in enumerate(records):
        parts.append(dict(id=r["id"],component_key="semantic",artifact_id="r2-semantic-candidates",label=r["kind"],kind="semantic_candidate",
            start_frame=None,end_frame=None,locator_json=dict(kind="json_pointer",pointer="/records/"+str(n)),
            summary_md="Private provider candidate; independent accuracy not assessed",summary_json=dict(native_interval=r["native_interval"],lane=r["lane"],response_sha256=r["response_sha256"]),state="CANDIDATE"))
    sums["package"]["summary_md"]="Private R2 semantic evidence successor; retained technical K01 unchanged"
    sums["package"]["summary_json"]["r2_c02"]=dict(parent_build_id=bid,parent_seal_sha256=parent_seal,projection_sha256=sha(proj),records=len(records),acceptedClaims=0)
    for k in ("semantic","evidence"):sums["components"][k]=dict(summary_md="Private source-bound evidence candidates",summary_json={})
    desc=dict(format=p["format"],source=bp["source"],timeline=clock,build=dict(id="0"*64,status="PARTIAL",producer_head=pm["head"],producer_manifest_sha256=sha(producer),plan_sha256=sha(br),profile_sha256=p["profile_sha256"]),
        rights={v["usage"]:dict(status=v["status"],receipt_sha256=v["receipt_sha256"]) for v in old["rights"]},components=comps,provenance=pr,artifacts=arts,acceptedClaims=0)
    return desc,sums,parts,out,projection

def publish(*,parent,stage,destination,contract,source,native,**kw):
    parent,stage,destination,contract,source=map(P,(parent,stage,destination,contract,source))
    require(stage.is_dir() and not any(stage.iterdir()) and stage.resolve()!=parent.resolve() and parent.resolve() not in stage.resolve().parents,"fresh stage")
    desc,sums,parts,out,z=prepare(parent=parent,source=source,native=native,**kw)
    return publish_projection(parent=parent,stage=stage,destination=destination,contract=contract,source=source,native=native,
        prepared=(desc,sums,parts,out,z),parent_seal=kw["parent_seal"],new_raw=kw["new_raw"],legacy_raw=kw["legacy_raw"])

def publish_projection(*,parent,stage,destination,contract,source,native,prepared,parent_seal,new_raw,legacy_raw=None):
    parent,stage,destination,contract,source=map(P,(parent,stage,destination,contract,source))
    require(stage.is_dir() and not any(stage.iterdir()) and stage.resolve()!=parent.resolve() and parent.resolve() not in stage.resolve().parents,"fresh stage")
    desc,sums,parts,out,z=prepared
    for a in desc["artifacts"]:
        path=a["path"];f=stage/path;f.parent.mkdir(parents=True,exist_ok=True)
        if path in out:f.write_bytes(out[path])
        else:shutil.copyfile(sap.safe(parent,path),f)
    sap.validate(stage,desc,sums,parts,contract,source_path=source,source_clock=native)
    bid=sap.index(stage,desc,sums,parts,contract)
    (stage/"manifest.md").write_bytes(c.render_indexed_manifest(stage,None))
    expected=dict(build_id=bid,manifest_sqlite_sha256=c.file_sha(stage/"manifest.sqlite"),manifest_md_sha256=c.file_sha(stage/"manifest.md"))
    def verify_stage(path,anchors):
        require(path==stage and anchors==expected,"stage binding")
        sap.validate(stage,desc,sums,parts,contract,source_path=source,source_clock=native)
        return True
    final,receipt=s04.publish(stage,destination,expected,verify_stage=verify_stage)
    anchor={k:receipt[k] for k in ("source_sha256","build_id","seal_sha256")}
    member=k02.Member(destination,anchor,authorize=lambda s,b,h:(s,b,h)==tuple(anchor[k] for k in ("source_sha256","build_id","seal_sha256")))
    proj=json.loads(member.bytes("r2-semantic-candidates"))
    require(proj==z and (legacy_raw is None or member.bytes("r2-legacy-original")==legacy_raw) and member.bytes("r2-v2-original")==new_raw,"exact candidate bytes")
    for n,r in enumerate(proj["records"]):
        ref={"artifact_id":"r2-semantic-candidates","artifact_sha256":member.assets["r2-semantic-candidates"][1],"part_id":r["id"]}
        require(member.evidence(ref)==r,"K02 candidate pointer readback")
        container=proj[r["lane"]] if r["lane"]!="legacy_raw" else json.loads(member.bytes("r2-legacy-original"))
        obj=k02.pointer(container,r["pointer"])
        require(scope(proj["clock"],obj)==r["native_interval"] and obj.get("evidence_ids",[])==r["evidence_ids"],"K02 candidate source locator")
    # Actual retained K01 mix playback via existing K02 API, not an inferred
    # semantic segment/stem. All old record IDs and rights stay unchanged.
    playable=next((ref for rec,ref in member.records.values() if rec["kind"]=="mix_reference" and rec["interval"] is not None),None)
    require(playable is not None,"retained playable reference")
    _,play=member.render(playable,source,native)
    require(play["sample_equal"] and sap.verify(parent,expected_seal=parent_seal)==proj["parent_build_id"],"playback/parent seal")
    return {"receipt":receipt,"stage":expected,"semantic_records":len(proj["records"]),"retained_knowledge":len(member.records),
        "legacy_inspection":proj.get("legacy_inspection"),"new_inspection":proj["new_inspection"],"playback":play,
        "role_scope":"CANDIDATE_ASSETS_ONLY_EXISTING_CANONICAL_ROLES_UNCHANGED","acceptedClaims":0}
