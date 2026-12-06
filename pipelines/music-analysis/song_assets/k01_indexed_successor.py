"""K01 private canonical song-knowledge successor using existing SAP DDL.

The professional view is an advisory projection, not a newly attested
canonical provider review/adaptation pair. Current upstream resolvers remain
mandatory. No publication, final seal or rights grant.
"""
import copy,json,pathlib,shutil
import sap
import sap_v2_contract as c
import s03_indexed_successor as s03
import k01_song_knowledge as k
import k01_professional_view as pv
from pipeline_v2_normalize import sha
P=pathlib.Path
def build_id(root):
    db=sap.ro(root/"manifest.sqlite")
    try:
        bid=db.execute("SELECT build_id FROM package").fetchone()[0]
        c.need(sap.build_identity(db)==bid,"K01 logical build identity")
        return bid
    finally:db.close()

RECIPE_SHA=sha(c.canonical(dict(format="audio-kg-k01-index-recipe/1",scope="SOURCE_LOCAL_CANDIDATES",stable_ids="K01",rights="UNCHANGED")))

def projection(parent,raw,producer):
    z=json.loads(raw);old=s03.parent_snapshot(parent);p=old["package"][0]
    pm=json.loads(producer)
    c.need(c.canonical(pm)==producer and set(pm)=={"format","head","assets","acceptedClaims"} and pm["format"]=="audio-kg-k01-producer/1" and pm["acceptedClaims"]==0 and len(pm["head"])==40 and all(x in "0123456789abcdef" for x in pm["head"]) and pm["assets"] and all(c.pin(h) for h in pm["assets"].values()),"K01 producer manifest")
    c.need(z["source_sha256"]==p["content_sha256"] and z["clock"]=={a:p[a] for a in z["clock"]} and z["parent_build_id"]==build_id(parent) and z["acceptedClaims"]==0,"K01 parent binding")
    buildplan=sap.read_json(parent/"evidence/build-plan.json")
    buildplan["producer_head"]=pm["head"];buildplan["producer_manifest_sha256"]=sha(producer)
    buildplan["methods"]["k01-song-knowledge"]=RECIPE_SHA
    buildplan["input_pins"].update(k01_parent_build=z["parent_build_id"],k01_parent_index=c.file_sha(parent/"manifest.sqlite"),k01_projection=sha(raw),k01_kg_overlay=z["kg_overlay_sha256"])
    buildplan["budgets"]["k01_scope"]="source-local advisory knowledge only"
    bp=c.canonical(buildplan)
    comps={v["key"]:dict(status=v["status"],reason=v["reason"],artifacts=[]) for v in old["component"]}
    for v in old["component_artifact"]:comps[v["component_key"]]["artifacts"].append(v["artifact_id"])
    arts=[copy.deepcopy(v["descriptor_json"]) for v in old["artifact"]]
    pr=[copy.deepcopy(v["descriptor_json"]) for v in old["provenance"]]
    parts=copy.deepcopy(old["part"])
    sums=dict(package=s03._summary(p),components={v["key"]:s03._summary(v) for v in old["component"]},artifacts={v["id"]:s03._summary(v) for v in old["artifact"]})
    pid="k01-"+sha(raw)[:24]
    c.need(pid not in {v["id"] for v in pr},"K01 provenance collision")
    pr.append(dict(id=pid,method="K01 source-local advisory projection",producer_manifest_sha256=sha(producer),
        model_checkpoint_sha256=None,config_sha256=RECIPE_SHA,input_sha256=[z["source_sha256"],z["p08_report_sha256"],z["s03_bundle_sha256"],sha(raw),z["kg_overlay_sha256"]],
        historical_stage=None,external_receipt_sha256=None))
    out={"evidence/build-plan.json":bp}
    for v in arts:
        if v["id"]=="build-plan":v.update(sha256=sha(bp),bytes=len(bp),provenance_id=pid)
    def add(id,path,blob,component):
        c.need(id not in {a["id"] for a in arts} and path not in {a["path"] for a in arts},"K01 asset collision")
        out[path]=blob
        arts.append(dict(id=id,path=path,sha256=sha(blob),bytes=len(blob),media_type="application/json",provenance_id=pid,waveform=None))
        comps[component]["artifacts"].append(id);comps[component].update(status="PARTIAL",reason="Scoped source-local candidate evidence only")
        sums["artifacts"][id]=dict(summary_md=path,summary_json={})
    view=c.canonical(pv.professional(z))
    add("song-knowledge","evidence/song-knowledge.json",raw,"semantic")
    add("k01-professional","evidence/k01-professional.json",view,"semantic")
    add("k01-producer","evidence/k01-producer.json",producer,"evidence")
    # JSON pointers identify actual record objects. Native scope is inside
    # the object; do not pretend pointer parts have qualified time mapping.
    for i,x in enumerate(z["records"]):
        parts.append(dict(id=x["id"],component_key="semantic",artifact_id="song-knowledge",label=x["kind"],kind="song_knowledge",
            start_frame=None,end_frame=None,locator_json=dict(kind="json_pointer",pointer="/records/"+str(i)),
            summary_md="Source-local "+x["state"]+"; no independent truth",summary_json=dict(knowledge_state=x["state"],native_interval=x["interval"]),
            state={"MISSING":"AMBIGUOUS","MEASURED_SCOPE":"MEASURED","CANDIDATE":"CANDIDATE"}[x["state"]]))
    roles=sums["package"]["summary_json"]["sap_v2_output"]["roles"]
    c.need(roles["song_knowledge"]["status"]=="NOT_RUN","K01 prior role")
    roles["song_knowledge"]=dict(status="PARTIAL",reason="Scoped measured/candidate knowledge; no claim admission",artifact_id="song-knowledge",witness_sha256=sha(raw))
    sums["package"]["summary_md"]="Private K01 successor; source-bound advisory song knowledge"
    sums["package"]["summary_json"]["k01"]=dict(parent_build_id=z["parent_build_id"],projection_sha256=sha(raw),professional_sha256=sha(view),acceptedClaims=0)
    for x in ("semantic","evidence"):sums["components"][x]=dict(summary_md="Scoped K01 evidence",summary_json={})
    desc=dict(format=p["format"],source=buildplan["source"],timeline=buildplan["timeline"],
        build=dict(id="0"*64,status="PARTIAL",producer_head=pm["head"],producer_manifest_sha256=sha(producer),
            plan_sha256=sha(bp),profile_sha256=p["profile_sha256"]),
        rights={v["usage"]:dict(status=v["status"],receipt_sha256=v["receipt_sha256"]) for v in old["rights"]},
        components=comps,provenance=pr,artifacts=arts,acceptedClaims=0)
    return desc,sums,parts,out

def stage(p08,parent,dest,source,native,contract,plan_sha,report_sha,bundle_sha,s03_producer_sha,producer,*,authorize,verify_receipt):
    p08,parent,dest,contract=map(P,(p08,parent,dest,contract))
    c.need(dest.is_dir() and not dest.is_symlink() and not list(dest.iterdir()) and all(dest.resolve()!=p.resolve() and p.resolve() not in dest.resolve().parents for p in (p08,parent)),"K01 fresh successor")
    args=(p08,parent,contract,plan_sha,report_sha,bundle_sha,s03_producer_sha)
    kw=dict(authorize=authorize,verify_receipt=verify_receipt)
    raw=k.derive(*args,**kw)
    desc,sums,parts,out=projection(parent,raw,producer)
    for a in desc["artifacts"]:
        path=a["path"];f=dest/path;f.parent.mkdir(parents=True,exist_ok=True)
        if path in out:f.write_bytes(out[path])
        else:shutil.copyfile(sap.safe(parent,path),f)
    sap.validate(dest,desc,sums,parts,contract,source_path=P(source),source_clock=native)
    sap.index(dest,desc,sums,parts,contract)
    (dest/"manifest.md").write_bytes(c.render_indexed_manifest(dest,None))
    return readback(p08,parent,dest,contract,plan_sha,report_sha,bundle_sha,s03_producer_sha,sha(raw),sha(producer),**kw)

def readback(p08,parent,dest,contract,plan_sha,report_sha,bundle_sha,s03_producer_sha,knowledge_sha,producer_sha,*,authorize,verify_receipt):
    p08,parent,dest,contract=map(P,(p08,parent,dest,contract))
    raw=k.derive(p08,parent,contract,plan_sha,report_sha,bundle_sha,s03_producer_sha,authorize=authorize,verify_receipt=verify_receipt)
    producer=sap.safe(dest,"evidence/k01-producer.json").read_bytes()
    c.need(sha(raw)==knowledge_sha and sha(producer)==producer_sha,"K01 successor anchors")
    desc,sums,parts,out=projection(parent,raw,producer)
    for a in desc["artifacts"]:
        f=sap.safe(dest,a["path"])
        c.need(f.stat().st_size==a["bytes"] and c.file_sha(f)==a["sha256"],"K01 successor artifact bytes")
    c.need(sap.inventory(dest)=={a["path"] for a in desc["artifacts"]}|{"manifest.sqlite","manifest.md"},"K01 successor inventory")
    report=c.read_indexed_output(dest,None)
    c.need(report["status"]=="PARTIAL" and report["roles"]["song_knowledge"]["status"]=="PARTIAL" and all(v["status"]!="AVAILABLE" for v in report["roles"].values()),"K01 successor role scope")
    # Use the existing index builder as a deterministic independent expected
    # table projection; compare actual tables, not a self-computed identity.
    import tempfile
    with tempfile.TemporaryDirectory(prefix="k01-expected-index-") as d:
        expected_root=P(d);shutil.copyfile(sap.safe(parent,"metadata.json"),expected_root/"metadata.json")
        expected_bid=sap.index(expected_root,desc,sums,parts,contract)
        expected=s03.parent_snapshot(expected_root)
    actual=s03.parent_snapshot(dest)
    c.need(actual==expected and build_id(dest)==expected_bid,"K01 successor index drift")
    c.need((dest/"manifest.md").read_bytes()==c.render_indexed_manifest(dest,None),"K01 successor Markdown")
    c.need(all(v["status"]=="UNKNOWN" for v in actual["rights"]),"K01 no rights")
    return dict(build_id=expected_bid,parent_build_id=json.loads(raw)["parent_build_id"],
        knowledge_sha256=knowledge_sha,producer_sha256=producer_sha,manifest_sqlite_sha256=c.file_sha(dest/"manifest.sqlite"),
        manifest_md_sha256=c.file_sha(dest/"manifest.md"),assets=len(desc["artifacts"]),parts=len(parts),knowledge_parts=len(json.loads(raw)["records"]),status="PARTIAL",acceptedClaims=0)
