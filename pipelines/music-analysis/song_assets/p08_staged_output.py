"""P08 private SAP staged projection via existing SAP index and renderer.

No publisher, seal, source acquisition or rights grant. Only the normalized
report drives quality; all referenced original evidence bytes remain indexed.
"""
import base64,json,pathlib,io,shutil
import numpy as np
import sap
import sap_v2_contract as c
import pipeline_v2_normalize as n
P=pathlib.Path
CONTRACT=("manifest-index.sql","manifest.schema.json","records.schema.json","song-review.schema.json","creative-adaptation.schema.json")
UNITS={"start_frame":"source-frame","end_frame":"source-frame-exclusive","rms_linear":"linear-full-scale","peak_linear":"linear-full-scale","samples_above_full_scale":"sample-count",
       "frame":"source-frame","hz":"Hz","valid":"boolean","rms":"linear-full-scale","native_interval":"source-frame","voiced_coverage":"fraction","descriptor":"grouped-log-power","native_support":"source-frame"}

def stem_rows(p,data):
    """Optional canonical waveform delivery from an authenticated P03 manifest.
    Legacy observations remain evidence-only; never infer ALIGNED_FULL."""
    rows={}
    for x in p["observations"]:
        role=x["role"]
        if not role.startswith("stem_") or x["status"]!="PARTIAL":continue
        raw=data[x["payload_sha256"]];z=json.loads(raw)
        if z.get("format")!="audio-kg-v2-local-stem-assets/1":continue
        c.need(z["source_sha256"]==p["source_sha256"] and z["clock"]==p["clock"] and z["acceptedClaims"]==0,"P08 stem scope")
        k=role.removeprefix("stem_");a=z["assets"][k];w=a["waveform"]
        c.need(role not in rows and a["role"]==role and a["status"]=="PARTIAL" and a["source_interval"]==[0,p["clock"]["frame_count"]] and w["mapping"]=="NATIVE_GEOMETRY_ONLY","P08 stem geometry")
        rows[role]=dict(path=c.ROLES[role][2][0],sha256=a["sha256"],bytes=a["bytes"],receipt=x["receipt_sha256"],waveform=dict(track=k,recipe_sha256=z["binding_sha256"],**{key:v for key,v in w.items() if key!="mapping"},mapping="UNKNOWN"))
    return rows

def stage(root,source,native,contract,plan,anchor,report,files,*,producer_head,producer_manifest,read_blob,authorize,verify_receipt,stem_files=None):
    root=P(root);contract=P(contract);source=P(source)
    c.need(root.is_dir() and not root.is_symlink() and not list(root.iterdir()),"P08 fresh stage")
    schema=(contract/"records.schema.json").read_bytes()
    kwargs=dict(read_blob=read_blob,authorize=authorize,verify_receipt=verify_receipt)
    z=n.readback(plan,anchor,schema,report,files,**kwargs);p=json.loads(plan)
    pm=json.loads(producer_manifest)
    c.need(c.canonical(pm)==producer_manifest and set(pm)=={"format","head","assets","acceptedClaims"} and pm["format"]=="audio-kg-p08-producer/1" and pm["head"]==producer_head and pm["acceptedClaims"]==0 and pm["assets"] and all(c.pin(h) for h in pm["assets"].values()),"P08 producer manifest")
    producer_manifest_sha256=n.sha(producer_manifest)
    s=z["source_sha256"];clock=z["clock"]
    c.need(s==c.file_sha(source) and {k:native.timeline[k] for k in clock}==clock,"P08 stage source")
    comps={k:dict(status="NOT_RUN",reason="no scoped output",artifacts=[]) for k in sap.COMPONENTS}
    arts=[];roles={k:dict(status=v["status"],reason=v["reason"],artifact_id=None,witness_sha256=None) for k,v in z["roles"].items()}
    provenance={}
    def prov(pid,receipt):
        q=dict(id=pid,method="P08 scoped normalization; original provenance retained",producer_manifest_sha256=producer_manifest_sha256,
            model_checkpoint_sha256=None,config_sha256=anchor,input_sha256=[s,receipt],historical_stage=None,external_receipt_sha256=None)
        if pid in provenance:c.need(provenance[pid]==q,"P08 provenance collision")
        else:provenance[pid]=q
    prov("p08",anchor)
    def add(id,path,raw,component,pid="p08"):
        f=root/path;f.parent.mkdir(parents=True,exist_ok=True)
        with f.open("xb") as o:o.write(raw)
        arts.append(dict(id=id,path=path,sha256=n.sha(raw),bytes=len(raw),media_type={".json":"application/json",".jsonl":"application/x-ndjson",".npz":"application/x-npz"}[f.suffix],provenance_id=pid,waveform=None))
        comp=comps[component];comp.update(status="PARTIAL",reason="scoped candidate or evidence only");comp["artifacts"].append(id)
    def attach(role,id,receipt):
        c.need(roles[role]["status"]=="PARTIAL","P08 stage role status")
        roles[role].update(artifact_id=id,witness_sha256=receipt)
    # The existing SAP contract uses fixed role paths. Evidence-only stems and
    # historical text do not masquerade as canonical waveform/semantic files.
    byid={x["id"]:x for x in p["observations"]}
    pins={x[k] for x in byid.values() for k in ("receipt_sha256","payload_sha256") if x[k] is not None}
    if p["alignment"]:pins.update(p["alignment"][k] for k in ("mapping_sha256","receipt_blob_sha256"))
    if p["preseal"]:pins.add(p["preseal"]["snapshot_sha256"])
    if p.get("historical_text"):pins.add(p["historical_text"]["map_sha256"])
    data={h:n.resolve(h,read_blob) for h in sorted(pins)}
    c.need(sum(map(len,data.values()))<=64*1024**2,"P08 staged original bytes bound")
    add("p08-originals","evidence/p08-originals.json",c.canonical(dict(format="audio-kg-p08-original-objects/1",objects={h:base64.b64encode(v).decode("ascii") for h,v in data.items()},acceptedClaims=0)),"evidence")
    add("p08-plan","evidence/p08-plan.json",plan,"evidence")
    add("p08-producer","evidence/p08-producer.json",producer_manifest,"evidence")
    add("quality","quality.json",report,"metadata")
    attach("quality","quality",n.sha(report))
    features={}
    for oid in sorted(p.get("numeric",[])):
        x=byid[oid];role=x["role"]
        c.need(roles[role]["artifact_id"] is None,"P08 multiple numeric canonical candidates")
        raw=data[x["payload_sha256"]];add(role,c.ROLES[role][2][0],raw,c.ROLES[role][0]);attach(role,role,x["receipt_sha256"])
        with np.load(io.BytesIO(raw),allow_pickle=False) as a:
            features[role]=dict(arrays={k:dict(shape=list(a[k].shape),dtype=str(a[k].dtype),unit=UNITS[k],
                axes=["observation"]+([ "frequency-group" if k=="descriptor" else "endpoint"] if a[k].ndim==2 else [])) for k in a.files})
    meta=dict(content_sha256=s,title=None,artist=None,language=None,features=features)
    add("metadata","metadata.json",c.canonical(meta),"metadata")
    if roles["metadata"]["status"]=="PARTIAL":attach("metadata","metadata",n.sha(report))
    parts=[]
    for role,raw in sorted(files.items()):
        add(role,c.ROLES[role][2][0],raw,c.ROLES[role][0]);attach(role,role,n.sha(report))
        for line in raw.splitlines():
            event=json.loads(line);ref=z["event_refs"][event["id"]];orig=byid[ref["observation_id"]]
            prov(event["provenance_id"],orig["receipt_sha256"])
            parts.append(dict(id=event["id"],component_key=c.ROLES[role][0],artifact_id=role,label=event["kind"],kind=event["kind"],
                start_frame=event["start_frame"],end_frame=event["end_frame"],locator_json=dict(kind="record",id=event["id"]),
                summary_md="Scoped normalized candidate; original event preserved",summary_json=dict(original=ref),state=event["state"]))
    # Actual waveform bytes remain outside the bounded original-object archive.
    wave_rows=stem_rows(p,data) if stem_files is not None else {}
    if stem_files is not None:
        c.need(set(wave_rows)==set(stem_files) and len(wave_rows)==4,"P08 complete four-stem delivery")
        for role,row in sorted(wave_rows.items()):
            src=P(stem_files[role]);c.need(src.is_file() and not src.is_symlink() and src.stat().st_size==row["bytes"] and c.file_sha(src)==row["sha256"],"P08 actual stem file")
            dest=root/row["path"];dest.parent.mkdir(exist_ok=True);shutil.copyfile(src,dest)
            pid="p08-"+role;prov(pid,row["receipt"])
            arts.append(dict(id=role,path=row["path"],sha256=row["sha256"],bytes=row["bytes"],media_type="audio/wav",provenance_id=pid,waveform=row["waveform"]))
            comps["stems"].update(status="PARTIAL",reason="Native geometry only; acoustic fitness unassessed");comps["stems"]["artifacts"].append(role)
            attach(role,role,row["receipt"])
    # Index references without claiming unqualified waveform alignment or semantic fitness.
    for role,row in roles.items():
        if row["status"]=="PARTIAL" and row["artifact_id"] is None:
            comp=comps[c.ROLES[role][0]];comp.update(status="PARTIAL",reason="Evidence-only reference; no canonical role artifact")
            if "p08-originals" not in comp["artifacts"]:comp["artifacts"].append("p08-originals")
    for role,row in roles.items():
        if row["status"]=="FAILED":
            comp=comps[c.ROLES[role][0]]
            if comp["status"]=="NOT_RUN":comp.update(status="FAILED",reason="Retained failed observation; no qualified output")
            if "p08-originals" not in comp["artifacts"]:comp["artifacts"].append("p08-originals")
    src=dict(content_sha256=s,bytes=source.stat().st_size,source_ref="local-admitted:p08",decode_recipe_sha256=native.recipe_sha256)
    profile=dict(name="analysis",required=sap.PROFILES["analysis"],retention="REFERENCE_ONLY")
    buildplan=dict(format="audio-kg-sap-plan/1",canonicalizer="python-json-sorted-v1",source=src,timeline=native.timeline,
        producer_head=producer_head,producer_manifest_sha256=producer_manifest_sha256,profile=profile,renderer="sap-md/1",
        methods={"source-clock":native.recipe_sha256,"p08-normalization":anchor},input_pins={"native_clock":native.receipt,"p08_plan":anchor,"p08_report":n.sha(report)},
        budgets={"scope":"private staged normalized candidates"},contract_pins={k:c.file_sha(contract/k) for k in CONTRACT})
    add("build-plan","evidence/build-plan.json",c.canonical(buildplan),"evidence")
    desc=dict(format="audio-kg-song-asset/1",source=src,timeline=native.timeline,
        build=dict(id="0"*64,status="PARTIAL",producer_head=producer_head,producer_manifest_sha256=producer_manifest_sha256,
                   plan_sha256=n.sha(c.canonical(buildplan)),profile_sha256=n.sha(c.canonical(profile))),
        rights={k:dict(status="UNKNOWN",receipt_sha256=None) for k in c.USAGES},components=comps,
        provenance=list(provenance.values()),artifacts=arts,acceptedClaims=0)
    summary=lambda text:dict(summary_md=text,summary_json={})
    sums=dict(package=dict(summary_md="Private P08 staged candidates; no production or musical truth",summary_json=dict(sap_v2_output=c.output_descriptor(c.profile("analysis",s,{}),roles))),
              components={k:summary(k) for k in comps},artifacts={a["id"]:summary(a["path"]) for a in arts})
    sap.validate(root,desc,sums,parts,contract,source_path=source,source_clock=native)
    bid=sap.index(root,desc,sums,parts,contract)
    md=c.render_indexed_manifest(root,None)
    (root/"manifest.md").write_bytes(md)
    return readback(root,plan,anchor,report,files,schema,**kwargs)

def readback(root,plan,anchor,report,files,schema,**kwargs):
    root=P(root);z=n.readback(plan,anchor,schema,report,files,**kwargs)
    staged=c.read_indexed_output(root,None)
    c.need(staged["source_sha256"]==z["source_sha256"] and staged["clock"]==z["clock"] and staged["status"]=="PARTIAL","P08 indexed scope")
    c.need({k:v["status"] for k,v in staged["roles"].items()}=={k:v["status"] for k,v in z["roles"].items()},"P08 indexed role drift")
    c.need(sap.safe(root,"quality.json").read_bytes()==report and sap.safe(root,"evidence/p08-plan.json").read_bytes()==plan,"P08 indexed normalization bytes")
    for role,raw in files.items():c.need(sap.safe(root,c.ROLES[role][2][0]).read_bytes()==raw,"P08 indexed event bytes")
    p=json.loads(plan);obs={o["id"]:o for o in p["observations"]}
    pins={o[k] for o in obs.values() for k in ("receipt_sha256","payload_sha256") if o[k] is not None}
    if p["alignment"]:pins.update(p["alignment"][k] for k in ("mapping_sha256","receipt_blob_sha256"))
    if p["preseal"]:pins.add(p["preseal"]["snapshot_sha256"])
    if p.get("historical_text"):pins.add(p["historical_text"]["map_sha256"])
    originals=sap.read_json(sap.safe(root,"evidence/p08-originals.json"))
    c.need(originals["format"]=="audio-kg-p08-original-objects/1" and originals["acceptedClaims"]==0 and set(originals["objects"])==pins,"P08 original object inventory")
    for h,value in originals["objects"].items():c.need(base64.b64decode(value,validate=True)==n.resolve(h,kwargs["read_blob"]),"P08 original readback")
    for oid in p.get("numeric",[]):
        o=obs[oid];c.need(sap.safe(root,c.ROLES[o["role"]][2][0]).read_bytes()==n.resolve(o["payload_sha256"],kwargs["read_blob"]),"P08 indexed numeric bytes")
    c.need((root/"manifest.md").read_bytes()==c.render_indexed_manifest(root,None),"P08 staged Markdown")
    c.need(not (root/"seal.json").exists(),"P08 unexpected seal")
    db=sap.ro(root/"manifest.sqlite")
    try:
        bid,head,pm,bp=db.execute("SELECT build_id,producer_head,producer_manifest_sha256,plan_sha256 FROM package").fetchone()
        braw=sap.safe(root,"evidence/build-plan.json").read_bytes();build=json.loads(braw)
        c.need(n.sha(braw)==bp and build["producer_head"]==head and build["producer_manifest_sha256"]==pm and build["input_pins"]["p08_plan"]==anchor and build["input_pins"]["p08_report"]==n.sha(report),"P08 indexed build plan")
        m=sap.safe(root,"evidence/p08-producer.json").read_bytes();c.need(n.sha(m)==pm and json.loads(m)["head"]==head,"P08 indexed producer manifest")
        c.need(sap.build_identity(db)==bid,"P08 indexed identity")
        actual={i:(component,k,aid,a,b,json.loads(loc),json.loads(sm),state) for i,component,k,aid,a,b,loc,sm,state in db.execute("SELECT id,component_key,kind,artifact_id,start_frame,end_frame,locator_json,summary_json,state FROM part")}
        expected={}
        for role,raw in files.items():
            for line in raw.splitlines():
                x=json.loads(line);expected[x["id"]]=(c.ROLES[role][0],x["kind"],role,x["start_frame"],x["end_frame"],dict(kind="record",id=x["id"]),dict(original=z["event_refs"][x["id"]]),x["state"])
        c.need(actual==expected,"P08 indexed part lineage")
        membership={tuple(x) for x in db.execute("SELECT component_key,artifact_id FROM component_artifact")}
        c.need(all((v[0],v[2]) in membership for v in actual.values()),"P08 indexed part membership")
        c.need(not db.execute("SELECT 1 FROM rights WHERE status='PERMITTED'").fetchone(),"P08 indexed rights")
        if any(staged["roles"][r]["artifact_id"] is not None for r in ("stem_vocals","stem_bass","stem_drums","stem_other")):
            data={h:n.resolve(h,kwargs["read_blob"]) for h in pins}
            rows=stem_rows(p,data);c.need(len(rows)==4,"P08 actual stem inventory")
            for role,row in rows.items():
                got=db.execute("SELECT descriptor_json FROM artifact WHERE id=?",(role,)).fetchone()
                c.need(got is not None and staged["roles"][role]["artifact_id"]==role and staged["roles"][role]["witness_sha256"]==row["receipt"],"P08 indexed stem binding")
                desc=json.loads(got[0]);c.need(all(desc[k]==row[k] for k in ("path","sha256","bytes","waveform")) and desc["provenance_id"]=="p08-"+role,"P08 indexed stem descriptor")
                f=sap.safe(root,row["path"]);c.need(f.stat().st_size==row["bytes"] and c.file_sha(f)==row["sha256"],"P08 indexed stem bytes")
        count=db.execute("SELECT count(*) FROM artifact").fetchone()[0]
        paths={x[0] for x in db.execute("SELECT path FROM artifact")}
        c.need(sap.inventory(root)==paths|{"manifest.sqlite","manifest.md"},"P08 staged inventory")
    finally:db.close()
    return dict(build_id=bid,manifest_sqlite_sha256=c.file_sha(root/"manifest.sqlite"),manifest_md_sha256=c.file_sha(root/"manifest.md"),
        indexed_artifacts=count,indexed_parts=len(actual),original_objects=len(pins),status="PARTIAL",role_states={k:v["status"] for k,v in staged["roles"].items()},
        missing_required=staged["missing_required"],acceptedClaims=0)

def read_staged(root,expected_plan_sha,expected_report_sha,schema,*,authorize,verify_receipt):
    """Independent consumer reopens the staged inputs, no caller-held blob map.

    Current authority and upstream receipt resolution remain mandatory; local
    self-consistency alone cannot authenticate external evidence.
    """
    root=P(root)
    plan=sap.safe(root,"evidence/p08-plan.json").read_bytes()
    report=sap.safe(root,"quality.json").read_bytes()
    c.need(n.sha(plan)==expected_plan_sha and n.sha(report)==expected_report_sha,"P08 staged anchor")
    f=sap.safe(root,"evidence/p08-originals.json")
    c.need(f.stat().st_size<=96*1024**2,"P08 original archive bound")
    obj=sap.read_json(f)
    c.need(obj["format"]=="audio-kg-p08-original-objects/1" and obj["acceptedClaims"]==0 and len(obj["objects"])<=260,"P08 staged original scope")
    blobs={}
    for h,value in obj["objects"].items():
        raw=base64.b64decode(value,validate=True)
        c.need(c.pin(h) and n.sha(raw)==h,"P08 staged object pin")
        blobs[h]=raw
    c.need(sum(map(len,blobs.values()))<=64*1024**2,"P08 staged decoded bound")
    z=json.loads(report);roles=z["normalized_files"]
    c.need(set(roles)<=set(n.KINDS),"P08 staged normalized role")
    files={k:sap.safe(root,c.ROLES[k][2][0]).read_bytes() for k in roles}
    return readback(root,plan,expected_plan_sha,report,files,schema,read_blob=blobs.get,authorize=authorize,verify_receipt=verify_receipt)
