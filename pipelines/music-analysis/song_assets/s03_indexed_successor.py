"""S03 fresh SAP successor, existing DDL and validated virtual interval records.

The parent P08 stage is immutable. Actual parent rederivation and current
resolvers are mandatory on readback. No seal, publication or rights grant.
"""
import copy,json,pathlib,shutil
import sap
import sap_v2_contract as c
import s03_interval_assets as intervals
from pipeline_v2_normalize import sha
P=pathlib.Path
def parent_snapshot(root):
    db=sap.ro(root/"manifest.sqlite")
    try:return sap.table_rows(db)
    finally:db.close()

def _summary(row):
    return dict(summary_md=row["summary_md"],summary_json=copy.deepcopy(row["summary_json"]))

def _projection(parent,raw,producer,contract):
    z=json.loads(raw);old=parent_snapshot(parent);p=old["package"][0]
    pm=json.loads(producer)
    c.need(c.canonical(pm)==producer and set(pm)=={"format","head","assets","acceptedClaims"} and pm["format"]=="audio-kg-s03-producer/1" and pm["acceptedClaims"]==0 and len(pm["head"])==40 and pm["assets"] and all(c.pin(h) for h in pm["assets"].values()),"S03 producer manifest")
    buildplan=sap.read_json(parent/"evidence/build-plan.json")
    c.need(z["source_sha256"]==p["content_sha256"] and z["clock"]=={k:p[k] for k in z["clock"]},"S03 parent source")
    buildplan["producer_head"]=pm["head"];buildplan["producer_manifest_sha256"]=sha(producer)
    buildplan["methods"]["s03-interval"]=intervals.RECIPE_SHA
    buildplan["input_pins"]["s03_parent_build"]=z["staged_build_id"]
    buildplan["input_pins"]["s03_parent_index"]=c.file_sha(parent/"manifest.sqlite")
    buildplan["input_pins"]["s03_bundle"]=sha(raw)
    buildplan["budgets"]["s03_scope"]="private virtual mix references only"
    bp=c.canonical(buildplan)
    comps={v["key"]:dict(status=v["status"],reason=v["reason"],artifacts=[]) for v in old["component"]}
    for v in old["component_artifact"]:comps[v["component_key"]]["artifacts"].append(v["artifact_id"])
    arts=[copy.deepcopy(v["descriptor_json"]) for v in old["artifact"]]
    pr=[copy.deepcopy(v["descriptor_json"]) for v in old["provenance"]]
    parts=copy.deepcopy(old["part"])
    sums=dict(package=_summary(p),components={v["key"]:_summary(v) for v in old["component"]},artifacts={v["id"]:_summary(v) for v in old["artifact"]})
    pid="s03-"+z["p08_report_sha256"][:24]
    c.need(pid not in {v["id"] for v in pr},"S03 provenance collision")
    pr.append(dict(id=pid,method="S03 virtual interval and relationship projection",producer_manifest_sha256=sha(producer),
        model_checkpoint_sha256=None,config_sha256=intervals.RECIPE_SHA,input_sha256=[z["source_sha256"],z["p08_report_sha256"],sha(raw)],
        historical_stage=None,external_receipt_sha256=None))
    out={"evidence/build-plan.json":bp}
    for v in arts:
        if v["id"]=="build-plan":v.update(sha256=sha(bp),bytes=len(bp),provenance_id=pid)
    def add(id,path,blob,component):
        out[path]=blob
        arts.append(dict(id=id,path=path,sha256=sha(blob),bytes=len(blob),media_type="application/x-ndjson" if path.endswith(".jsonl") else "application/json",provenance_id=pid,waveform=None))
        comps[component]["artifacts"].append(id);comps[component].update(status="PARTIAL",reason="Scoped candidate evidence only")
        sums["artifacts"][id]=dict(summary_md=path,summary_json={})
    rows=z["intervals"]
    ir=b"".join(c.canonical(x)+b"\n" for x in rows)
    add("s03-intervals","assets/intervals.jsonl",ir,"intervals")
    add("s03-relations","evidence/s03-relations.json",raw,"evidence")
    add("s03-producer","evidence/s03-producer.json",producer,"evidence")
    # All derived endpoint IDs are resolvable to actual successor artifacts.
    # The S01 relation endpoint build IDs remain original stage identities.
    locators={}
    for row in rows:
        i=row["id"];locators[i]=dict(artifact_id="s03-intervals",artifact_sha256=sha(ir),record_id=i)
        parts.append(dict(id=i,component_key="intervals",artifact_id="s03-intervals",label=row["kind"],kind=row["kind"],
            start_frame=row["start_frame"],end_frame=row["end_frame"],locator_json=dict(kind="record",id=i),
            summary_md="Virtual decoded mix reference; quality unassessed",summary_json=dict(evidence=z["evidence"][i],feature_refs=z["feature_references"][i]),state=row["state"]))
    oldparts={v["id"]:v for v in old["part"]};oldarts={v["id"]:v for v in old["artifact"]}
    for rel in z["relations"]:
        e=rel["to"];v=oldparts[e["record_id"]];a=oldarts[v["artifact_id"]]
        c.need(e["build_id"]==z["staged_build_id"] and e["observation_id"]==a["sha256"] and (e["start_frame"],e["end_frame"])==(v["start_frame"],v["end_frame"]),"S03 relation target")
        c.need(rel["from"]["record_id"] in locators and rel["from"]["observation_id"]==z["p08_report_sha256"],"S03 relation origin")
        locators[e["record_id"]]=dict(artifact_id=a["id"],artifact_sha256=a["sha256"],record_id=e["record_id"])
    loc=c.canonical(dict(format="audio-kg-s03-index-locators/1",parent_build_id=z["staged_build_id"],bundle_sha256=sha(raw),endpoints=locators,acceptedClaims=0))
    add("s03-locators","evidence/s03-locators.json",loc,"evidence")
    # JSON pointers index actual relation objects, not fabricated timed parts.
    for i,rel in enumerate(z["relations"]):
        parts.append(dict(id="s03-rel-"+rel["id"][:48],component_key="evidence",artifact_id="s03-relations",label=rel["predicate"],kind="relationship",
            start_frame=None,end_frame=None,locator_json=dict(kind="json_pointer",pointer="/relations/"+str(i)),summary_md="Temporal geometry only",
            summary_json=dict(relation_id=rel["id"]),state="CANDIDATE"))
    roles=sums["package"]["summary_json"]["sap_v2_output"]["roles"]
    roles["intervals"]=dict(status="PARTIAL",reason="Virtual mix-reference candidates; no aligned stem or independent music quality",artifact_id="s03-intervals",witness_sha256=sha(raw))
    sums["package"]["summary_md"]="Private S03 successor; virtual intervals and temporal relationships"
    sums["package"]["summary_json"]["s03"]=dict(parent_build_id=z["staged_build_id"],bundle_sha256=sha(raw),locators_sha256=sha(loc),acceptedClaims=0)
    for k in ("intervals","evidence"):
        sums["components"][k]=dict(summary_md="Scoped S03 indexed evidence",summary_json={})
    desc=dict(format=p["format"],source=buildplan["source"],timeline=buildplan["timeline"],
        build=dict(id="0"*64,status="PARTIAL",producer_head=pm["head"],producer_manifest_sha256=sha(producer),
            plan_sha256=sha(bp),profile_sha256=p["profile_sha256"]),
        rights={v["usage"]:dict(status=v["status"],receipt_sha256=v["receipt_sha256"]) for v in old["rights"]},
        components=comps,provenance=pr,artifacts=arts,acceptedClaims=0)
    return desc,sums,parts,out

def stage(parent,dest,source,native,contract,plan_sha,report_sha,producer,*,authorize,verify_receipt):
    parent,dest,contract=map(P,(parent,dest,contract))
    c.need(dest.is_dir() and not dest.is_symlink() and not list(dest.iterdir()) and parent.resolve()!=dest.resolve() and parent.resolve() not in dest.resolve().parents,"S03 fresh successor")
    schema=(contract/"records.schema.json").read_bytes()
    raw=intervals.derive(parent,plan_sha,report_sha,schema,authorize=authorize,verify_receipt=verify_receipt)
    desc,sums,parts,out=_projection(parent,raw,producer,contract)
    for a in desc["artifacts"]:
        path=a["path"];f=dest/path;f.parent.mkdir(parents=True,exist_ok=True)
        if path in out:f.write_bytes(out[path])
        else:shutil.copyfile(sap.safe(parent,path),f)
    sap.validate(dest,desc,sums,parts,contract,source_path=P(source),source_clock=native)
    sap.index(dest,desc,sums,parts,contract)
    (dest/"manifest.md").write_bytes(c.render_indexed_manifest(dest,None))
    return readback(parent,dest,contract,plan_sha,report_sha,sha(raw),sha(producer),authorize=authorize,verify_receipt=verify_receipt)

def readback(parent,dest,contract,plan_sha,report_sha,bundle_sha,producer_sha,*,authorize,verify_receipt):
    parent,dest,contract=map(P,(parent,dest,contract))
    raw=intervals.derive(parent,plan_sha,report_sha,(contract/"records.schema.json").read_bytes(),authorize=authorize,verify_receipt=verify_receipt)
    producer=sap.safe(dest,"evidence/s03-producer.json").read_bytes()
    c.need(sha(raw)==bundle_sha and sha(producer)==producer_sha,"S03 successor anchors")
    desc,sums,parts,out=_projection(parent,raw,producer,contract)
    for a in desc["artifacts"]:
        f=sap.safe(dest,a["path"])
        c.need(f.stat().st_size==a["bytes"] and c.file_sha(f)==a["sha256"],"S03 successor artifact bytes")
    c.need(sap.inventory(dest)=={a["path"] for a in desc["artifacts"]}|{"manifest.sqlite","manifest.md"},"S03 successor inventory")
    report=c.read_indexed_output(dest,None)
    c.need(report["status"]=="PARTIAL" and report["roles"]["intervals"]["status"]=="PARTIAL" and all(v["status"]!="AVAILABLE" for v in report["roles"].values()),"S03 successor role scope")
    db=sap.ro(dest/"manifest.sqlite")
    try:
        bid=db.execute("SELECT build_id FROM package").fetchone()[0]
        c.need(sap.build_identity(db)==bid,"S03 successor build identity")
        actual=sap.table_rows(db)
        c.need(actual["part"]==sorted(parts,key=lambda x:x["id"]),"S03 successor part readback")
        c.need({v["id"]:v["descriptor_json"] for v in actual["artifact"]}=={v["id"]:v for v in desc["artifacts"]},"S03 successor descriptors")
        c.need({v["id"]:v["descriptor_json"] for v in actual["provenance"]}=={v["id"]:v for v in desc["provenance"]},"S03 successor provenance")
        c.need({(v["component_key"],v["artifact_id"]) for v in actual["component_artifact"]}=={(k,i) for k,v in desc["components"].items() for i in v["artifacts"]},"S03 successor membership")
        p=actual["package"][0];src=desc["source"];b=desc["build"];clock=desc["timeline"]
        expected=dict(format=desc["format"],content_sha256=src["content_sha256"],source_bytes=src["bytes"],source_ref=src["source_ref"],decode_recipe_sha256=src["decode_recipe_sha256"],producer_head=b["producer_head"],producer_manifest_sha256=b["producer_manifest_sha256"],profile_sha256=b["profile_sha256"],plan_sha256=b["plan_sha256"],status=b["status"],sample_rate_hz=clock["sample_rate_hz"],frame_count=clock["frame_count"],source_channels=clock["source_channels"],summary_md=sums["package"]["summary_md"],summary_json=sums["package"]["summary_json"],accepted_claims=0)
        c.need(all(p[k]==v for k,v in expected.items()),"S03 successor package binding")
        c.need(all(all(a[k]==a["descriptor_json"][k] for k in ("id","path","sha256","bytes","media_type","provenance_id")) and _summary(a)==sums["artifacts"][a["id"]] for a in actual["artifact"]),"S03 indexed artifact columns")
        c.need(all(v["status"]==desc["components"][v["key"]]["status"] and v["reason"]==desc["components"][v["key"]]["reason"] and _summary(v)==sums["components"][v["key"]] for v in actual["component"]),"S03 indexed component state")
        c.need({v["usage"]:dict(status=v["status"],receipt_sha256=v["receipt_sha256"]) for v in actual["rights"]}==desc["rights"],"S03 indexed rights binding")
        c.need(all(v["status"]=="UNKNOWN" for v in actual["rights"]),"S03 no rights")
    finally:db.close()
    c.need((dest/"manifest.md").read_bytes()==c.render_indexed_manifest(dest,None),"S03 successor Markdown")
    z=json.loads(raw)
    return dict(build_id=bid,parent_build_id=z["staged_build_id"],bundle_sha256=bundle_sha,producer_sha256=producer_sha,
        manifest_sqlite_sha256=c.file_sha(dest/"manifest.sqlite"),manifest_md_sha256=c.file_sha(dest/"manifest.md"),
        assets=len(desc["artifacts"]),parts=len(parts),interval_parts=len(z["intervals"]),relation_parts=len(z["relations"]),status="PARTIAL",acceptedClaims=0)
