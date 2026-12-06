"""Anchored detached v2 consumer and final original-evidence locator projection.

No seal inside the hashed package, no new knowledge store, no usage grant.
Current authority must come from the caller, not the package or catalog.
"""
import base64,json,pathlib
import sap
import sap_v2_contract as c
import pipeline_v2_normalize as n
P=pathlib.Path

def open_result(root,source,build,seal,*,authorize):
    root=P(root)
    c.need(all(c.pin(v) for v in (source,build,seal)) and callable(authorize) and authorize(source,build,seal) is True,"S04 current result authority")
    c.need(sap.verify(root,expected_seal=seal)==build and sap.read_json(root/"seal.json")["format"]=="audio-kg-sap-seal/2","S04 final result anchor")
    view=c.read_indexed_output(root,None)
    c.need(view["source_sha256"]==source and view["status"]=="PARTIAL","S04 final scope")
    return view

def evidence(root,source,build,seal,contract,*,authorize,authorize_plan,verify_receipt):
    """Reconstruct final source/build/seal-bound mappings from actual indexed
    bytes, replay original normalization with current resolvers. Unselected
    evidence stays resolvable only via the archive, never a selected part.
    """
    root,contract=map(P,(root,contract))
    open_result(root,source,build,seal,authorize=authorize)
    plan=sap.safe(root,"evidence/p08-plan.json").read_bytes()
    raw=sap.safe(root,"quality.json").read_bytes();z=json.loads(raw);p=json.loads(plan);anchor=n.sha(plan)
    c.need(z["source_sha256"]==source and z["plan_sha256"]==anchor,"S04 original plan identity")
    archive=sap.safe(root,"evidence/p08-originals.json")
    c.need(archive.stat().st_size<=96*1024**2,"S04 archive bound")
    obj=sap.read_json(archive)
    c.need(obj["format"]=="audio-kg-p08-original-objects/1" and obj["acceptedClaims"]==0 and len(obj["objects"])<=260,"S04 archive scope")
    blobs={h:base64.b64decode(v,validate=True) for h,v in obj["objects"].items()}
    c.need(sum(map(len,blobs.values()))<=64*1024**2 and all(c.pin(h) and n.sha(v)==h for h,v in blobs.items()),"S04 original bytes")
    files={role:sap.safe(root,c.ROLES[role][2][0]).read_bytes() for role in z["normalized_files"]}
    n.readback(plan,anchor,(contract/"records.schema.json").read_bytes(),raw,files,read_blob=blobs.get,authorize=authorize_plan,verify_receipt=verify_receipt)
    obs={v["id"]:v for v in p["observations"]}
    db=sap.ro(root/"manifest.sqlite")
    try:
        art={i:(path,h) for i,path,h in db.execute("SELECT id,path,sha256 FROM artifact")}
        parts={i:(a,json.loads(l),json.loads(sm)) for i,a,l,sm in db.execute("SELECT id,artifact_id,locator_json,summary_json FROM part")}
    finally:db.close()
    c.need(art["p08-originals"]==("evidence/p08-originals.json",c.file_sha(archive)),"S04 final archive locator")
    byobs={}
    for i,ref in z["event_refs"].items():
        oid=ref["observation_id"];o=obs[oid];a,loc,summary=parts[i]
        c.need(a==o["role"] and loc==dict(kind="record",id=i) and summary["original"]==ref and oid in p["selected"][a],"S04 final selected record locator")
        byobs.setdefault(oid,[]).append(dict(part_id=i,artifact_id=a,artifact_sha256=art[a][1],record_id=i,original=ref))
    def locate(oid,h):
        o=obs[oid];c.need(o["payload_sha256"]==h and h in blobs and o["receipt_sha256"] in blobs,"S04 observation locator")
        return dict(observation_id=oid,object_sha256=h,receipt_sha256=o["receipt_sha256"],archive_artifact_id="p08-originals",archive_sha256=art["p08-originals"][1],
            archive_pointer="/objects/"+h,encoding="base64",selected_parts=sorted(byobs.get(oid,[]),key=lambda x:x["part_id"]))
    mapping=None
    if p["preseal"] is not None:
        m=z["preseal"];snap=c.load_snapshot(blobs[m["snapshot_sha256"]])
        c.need(not set(m["later"])&set(snap["unavailable"]),"S04 unavailable key drift")
        mapping=dict(snapshot_sha256=m["snapshot_sha256"],supplied={k:dict(original=snap["evidence"][k],final=locate(v["observation_id"],v["sha256"])) for k,v in m["supplied"].items()},
            later={k:locate(v["observation_id"],v["sha256"]) for k,v in m["later"].items()},unavailable=snap["unavailable"])
    historical=None
    if p["historical_text"]:
        h=p["historical_text"]
        historical=dict(scope="RETAINED_TEXT_ONLY",map_sha256=h["map_sha256"],map_archive_pointer="/objects/"+h["map_sha256"],
            children={role:locate(h[role+"_id"],obs[h[role+"_id"]]["payload_sha256"]) for role in ("review","adaptation")})
    return dict(format="audio-kg-s04-final-evidence/1",source_sha256=source,build_id=build,seal_sha256=seal,
        original_plan_sha256=anchor,original_report_sha256=n.sha(raw),selection_sha256=n.sha(c.canonical(p["selected"])),
        selected_parts=sorted([v for vv in byobs.values() for v in vv],key=lambda x:x["part_id"]),
        preseal=mapping,historical_text=historical,acceptedClaims=0)
