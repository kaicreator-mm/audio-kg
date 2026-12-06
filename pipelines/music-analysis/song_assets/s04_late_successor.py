"""S04 late source-local semantic successor, no native analysis execution.

Compare an authenticated sealed technical result with the independently
validated full K01 stage. Bind exact original selections and parent seal.
Only the late historical text lane is admitted by this bounded adapter.
"""
import base64,copy,json,pathlib,shutil,tempfile
import sap
import sap_v2_contract as c
import s03_indexed_successor as s03
import k01_indexed_successor as k01
from pipeline_v2_normalize import sha
P=pathlib.Path
def technical_plan(full):
    z=json.loads(full)
    c.need(c.canonical(z)==full and z["format"]=="audio-kg-p08-normalization-plan/2" and z["acceptedClaims"]==0,"S04 full plan")
    h=z["historical_text"];c.need(h is not None,"S04 retained text lane required")
    ids={h["review_id"],h["adaptation_id"]}
    c.need(len(ids)==2 and {x["role"] for x in z["observations"] if x["id"] in ids}=={"review","adaptation"},"S04 late observation identities")
    c.need(not ids.intersection(z["numeric"]) and not ids.intersection(i for v in z["selected"].values() for i in v),"S04 late technical selection")
    if z["preseal"]:
        c.need(not ids.intersection(v["observation_id"] for group in ("supplied","later") for v in z["preseal"][group].values()),"S04 cannot remove preseal evidence")
    z["observations"]=[x for x in z["observations"] if x["id"] not in ids];z["historical_text"]=None
    return c.canonical(z)

def binding(parent,full,parent_seal,*,authorize_parent):
    c.need(c.pin(parent_seal) and callable(authorize_parent) and authorize_parent(parent,parent_seal) is True,"S04 parent authority")
    bid=sap.verify(parent,expected_seal=parent_seal)
    before=s03.parent_snapshot(parent);after=s03.parent_snapshot(full)
    p=before["package"][0];q=after["package"][0]
    c.need(all(p[k]==q[k] for k in ("content_sha256","source_bytes","decode_recipe_sha256","sample_rate_hz","frame_count","source_channels")) and before["rights"]==after["rights"],"S04 late source clock/rights")
    raw=sap.safe(full,"evidence/p08-plan.json").read_bytes();old=sap.safe(parent,"evidence/p08-plan.json").read_bytes()
    c.need(technical_plan(raw)==old,"S04 native selection drift")
    x=sap.read_json(parent/"quality.json");y=sap.read_json(full/"quality.json")
    for k in ("source_sha256","clock","normalized_files","event_refs","alignment","preseal","numeric_quality","event_coverage","conflicts"):
        c.need(x[k]==y[k],"S04 technical evidence drift: "+k)
    c.need(x["historical_text"] is None and y["historical_text"]["audio_access"]=="NOT_USED","S04 late text scope")
    a=sap.read_json(parent/"evidence/p08-originals.json")["objects"];b=sap.read_json(full/"evidence/p08-originals.json")["objects"]
    c.need(all(b.get(h)==v for h,v in a.items()),"S04 original object drift")
    aa={z["id"]:z for z in before["artifact"]};bb={z["id"]:z for z in after["artifact"]}
    changed={"build-plan","quality","p08-plan","p08-originals"}
    same={}
    for i,v in aa.items():
        if i in changed:continue
        c.need(i in bb and v["sha256"]==bb[i]["sha256"] and v["descriptor_json"]==bb[i]["descriptor_json"],"S04 retained native asset drift")
        same[i]=v["sha256"]
    # Native part summaries may contain the earlier report identity only if
    # their original record reference remains identical; check exact rows.
    pp={v["id"]:v for v in after["part"]}
    c.need(all(pp.get(v["id"])==v for v in before["part"]),"S04 native part drift")
    oldprov={v["id"]:v for v in before["provenance"]};newprov={v["id"]:v for v in after["provenance"]}
    # P08 config pins change with the late plan. Native observation receipt
    # pins and method/producer identity must stay unchanged.
    for i,v in oldprov.items():
        if i=="p08":continue
        w=newprov[i];a0=dict(v["descriptor_json"]);b0=dict(w["descriptor_json"]);a0.pop("config_sha256");b0.pop("config_sha256")
        c.need(a0==b0,"S04 native provenance drift")
    return dict(format="audio-kg-s04-late-binding/1",source_sha256=p["content_sha256"],parent_build_id=bid,parent_seal_sha256=parent_seal,
        technical_plan_sha256=sha(old),late_plan_sha256=sha(raw),technical_report_sha256=sha(c.canonical(x)),late_report_sha256=sha(c.canonical(y)),
        preserved_assets=same,preserved_original_objects=sorted(a),added_original_objects=sorted(set(b)-set(a)),
        preserved_native_parts=sorted(v["id"] for v in before["part"]),historical_text_map_sha256=json.loads(raw)["historical_text"]["map_sha256"],
        selection_sha256=sha(c.canonical(json.loads(old)["selected"])),scope="RETAINED_TEXT_ONLY_NO_NATIVE_RERUN",acceptedClaims=0)

def project(full,record,producer):
    z=s03.parent_snapshot(full);p=z["package"][0];pm=json.loads(producer)
    c.need(c.canonical(pm)==producer and pm["format"]=="audio-kg-s04-producer/1" and pm["acceptedClaims"]==0 and len(pm["head"])==40 and pm["assets"] and all(c.pin(h) for h in pm["assets"].values()),"S04 producer")
    bp=sap.read_json(full/"evidence/build-plan.json");raw=c.canonical(record)
    bp["producer_head"]=pm["head"];bp["producer_manifest_sha256"]=sha(producer)
    bp["input_pins"].update(s04_parent_build=record["parent_build_id"],s04_parent_seal=record["parent_seal_sha256"],s04_late_binding=sha(raw),s04_full_build=k01.build_id(full))
    bp["methods"]["s04-late-binding"]=sha(c.canonical({"format":record["format"],"scope":record["scope"]}))
    br=c.canonical(bp)
    comps={v["key"]:dict(status=v["status"],reason=v["reason"],artifacts=[]) for v in z["component"]}
    for v in z["component_artifact"]:comps[v["component_key"]]["artifacts"].append(v["artifact_id"])
    arts=[copy.deepcopy(v["descriptor_json"]) for v in z["artifact"]];pr=[copy.deepcopy(v["descriptor_json"]) for v in z["provenance"]]
    sums=dict(package=s03._summary(p),components={v["key"]:s03._summary(v) for v in z["component"]},artifacts={v["id"]:s03._summary(v) for v in z["artifact"]})
    pid="s04-"+sha(raw)[:24]
    pr.append(dict(id=pid,method="S04 sealed parent late text binding",producer_manifest_sha256=sha(producer),model_checkpoint_sha256=None,config_sha256=sha(raw),input_sha256=[record["source_sha256"],record["parent_seal_sha256"],record["late_plan_sha256"]],historical_stage=None,external_receipt_sha256=None))
    out={"evidence/build-plan.json":br}
    for a in arts:
        if a["id"]=="build-plan":a.update(sha256=sha(br),bytes=len(br),provenance_id=pid)
    for i,path,data in (("s04-late-binding","evidence/s04-late-binding.json",raw),("s04-producer","evidence/s04-producer.json",producer)):
        c.need(i not in {a["id"] for a in arts},"S04 asset collision")
        out[path]=data;arts.append(dict(id=i,path=path,sha256=sha(data),bytes=len(data),media_type="application/json",provenance_id=pid,waveform=None))
        comps["evidence"]["artifacts"].append(i);sums["artifacts"][i]=dict(summary_md=path,summary_json={})
    sums["package"]["summary_json"]["s04"]=dict(parent_build_id=record["parent_build_id"],parent_seal_sha256=record["parent_seal_sha256"],binding_sha256=sha(raw),acceptedClaims=0)
    sums["package"]["summary_md"]="Private sealed technical parent successor; retained text candidates only"
    desc=dict(format=p["format"],source=bp["source"],timeline=bp["timeline"],build=dict(id="0"*64,status="PARTIAL",producer_head=pm["head"],producer_manifest_sha256=sha(producer),plan_sha256=sha(br),profile_sha256=p["profile_sha256"]),rights={v["usage"]:dict(status=v["status"],receipt_sha256=v["receipt_sha256"]) for v in z["rights"]},components=comps,provenance=pr,artifacts=arts,acceptedClaims=0)
    return desc,sums,z["part"],out

def stage(parent,full,dest,source,native,contract,parent_seal,producer,*,authorize_parent,verify_full):
    parent,full,dest,contract=map(P,(parent,full,dest,contract))
    c.need(dest.is_dir() and not dest.is_symlink() and not list(dest.iterdir()) and all(dest.resolve()!=x.resolve() and x.resolve() not in dest.resolve().parents for x in (parent,full)),"S04 fresh late successor")
    c.need(verify_full(full) is True,"S04 full stage authority")
    record=binding(parent,full,parent_seal,authorize_parent=authorize_parent);desc,sums,parts,out=project(full,record,producer)
    for a in desc["artifacts"]:
        path=a["path"];f=dest/path;f.parent.mkdir(parents=True,exist_ok=True)
        if path in out:f.write_bytes(out[path])
        else:shutil.copyfile(sap.safe(full,path),f)
    sap.validate(dest,desc,sums,parts,contract,source_path=P(source),source_clock=native);sap.index(dest,desc,sums,parts,contract)
    (dest/"manifest.md").write_bytes(c.render_indexed_manifest(dest,None))
    return readback(parent,full,dest,contract,parent_seal,producer,authorize_parent=authorize_parent,verify_full=verify_full)

def readback(parent,full,dest,contract,parent_seal,producer,*,authorize_parent,verify_full):
    parent,full,dest,contract=map(P,(parent,full,dest,contract))
    c.need(verify_full(full) is True,"S04 full stage authority")
    record=binding(parent,full,parent_seal,authorize_parent=authorize_parent);desc,sums,parts,out=project(full,record,producer)
    for a in desc["artifacts"]:
        f=sap.safe(dest,a["path"]);c.need(f.stat().st_size==a["bytes"] and c.file_sha(f)==a["sha256"],"S04 successor artifact")
    c.need(sap.inventory(dest)=={a["path"] for a in desc["artifacts"]}|{"manifest.sqlite","manifest.md"},"S04 successor inventory")
    with tempfile.TemporaryDirectory(prefix="s04-expected-") as tmp:
        tmp=P(tmp);shutil.copyfile(full/"metadata.json",tmp/"metadata.json");bid=sap.index(tmp,desc,sums,parts,contract)
        c.need(s03.parent_snapshot(tmp)==s03.parent_snapshot(dest) and k01.build_id(dest)==bid,"S04 successor index")
    c.need((dest/"manifest.md").read_bytes()==c.render_indexed_manifest(dest,None),"S04 successor Markdown")
    return dict(build_id=bid,manifest_sqlite_sha256=c.file_sha(dest/"manifest.sqlite"),manifest_md_sha256=c.file_sha(dest/"manifest.md"),binding_sha256=sha(c.canonical(record)),retained_assets=len(record["preserved_assets"]),retained_parts=len(record["preserved_native_parts"]),original_objects=len(record["preserved_original_objects"]),added_objects=len(record["added_original_objects"]),acceptedClaims=0)
