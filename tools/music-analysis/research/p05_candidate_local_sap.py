"""Private actual-source P05 SAP validation and local seal; no publication."""
import json, pathlib, shutil, sqlite3, sys, tempfile, time, resource
import numpy as np
import sap
import sap_v2_contract as c
from source_clock import NativeClock

REPLAY_HEAD="342c0283109d42de68d8b89d97320d3cfefa73ff"
REPLAY_BLOB="8e3fbbf5e85495d34f025c5803c6ad998c027301"
CONTRACT=("manifest-index.sql","manifest.schema.json","records.schema.json","song-review.schema.json","creative-adaptation.schema.json")
PATHS={"pitch":"features/pitch.npz","timbre":"features/timbre.npz","notes":"events/notes.jsonl","activity":"events/activity.jsonl"}
def git_blob(raw):
    import hashlib
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def run(w,repo):
    old=w/"t05-execution-7408431366";r=w/"t05-redispatch-7413398464"
    assert sap.file_sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895"
    assert sap.file_sha(w/"t05-live-candidate-7f8ca05.private.json")=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5"
    a=json.loads((old/"authenticated-comment.json").read_bytes())
    assert a["id"]==7408431366 and a["login"]=="kaicreator-mm" and sap.digest(a["body"].encode())=="67e7b59cd11f3bca2789cf276ef67095a30f1e19f777f672b96df04c01a244a0"
    assert "decision=ACCEPT_SCOPED_TWO_REAL_SONG_EXECUTION_ADMISSION" in a["body"]
    assert (r/"authority.txt").read_text().startswith("owner redispatch #236/7413398464")
    admitted={x["sha256"] for x in json.loads((w/"t05-live-candidate-7f8ca05.private.json").read_bytes())["sources"]}
    files=json.loads((old/"sources/manifest.json").read_bytes())["files"]
    assert len(files)==len(admitted)==2 and {f["sha256"] for f in files}==admitted
    raw=(repo/"docs/architecture/v020/sap-v2/P05-CANDIDATE-RETAINED-REPLAY-RESULT.json").read_bytes()
    assert git_blob(raw)==REPLAY_BLOB
    receipt=json.loads(raw);assert receipt["tested_head"]==REPLAY_HEAD and receipt["actual_exit"]==0
    contract=repo/"docs/architecture/v020/song-assets"
    root=pathlib.Path(tempfile.mkdtemp(prefix="sap-v2-p05-private-seal-",dir=w))
    for row in receipt["rows"]:
        t=time.monotonic();alias=row["alias"];s=row["source_sha256"];assert s in admitted
        m=next(x for x in files if x["sha256"]==s);source=sap.safe(old/"sources",m["file"]);assert sap.file_sha(source)==s
        prior=w/row["local_locator"];assert prior.resolve().is_relative_to(w.resolve()) and not prior.is_symlink()
        obs=sap.safe(prior,"observation.json").read_bytes();recipe=sap.safe(prior,"recipe.json").read_bytes()
        assert sap.digest(obs)==row["result_sha256"] and sap.digest(recipe)==row["recipe_sha256"]
        z=json.loads(obs);rc=json.loads(recipe);clock=z["clock"]
        assert z["source_sha256"]==rc["source_sha256"]==s and z["interval"]==rc["interval"]==[0,8*clock["sample_rate_hz"]] and z["status"]=="PARTIAL" and z["acceptedClaims"]==0
        assert z["artifacts"]==row["artifacts"] and z["recipe_sha256"]==row["recipe_sha256"]
        native=NativeClock(source,s,duration="long-360")
        assert {k:native.timeline[k] for k in clock}==clock
        d=root/alias;d.mkdir(mode=0o700)
        for path,pin in z["artifacts"].items():
            f=sap.safe(prior,path);assert f.stat().st_size==pin["bytes"] and sap.file_sha(f)==pin["sha256"]
            dest=d/path;dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True);shutil.copyfile(f,dest)
        payload=sap.read_json(d/"evidence/p05-payload.json")
        assert sap.file_sha(d/"evidence/p05-payload.json")==row["payload_sha256"] and payload["native_interval"]==z["interval"]
        components={k:dict(status="NOT_RUN",reason="outside bounded P05 scope",artifacts=[]) for k in sap.COMPONENTS};arts=[]
        def add(id,path,component):
            f=sap.safe(d,path);arts.append(dict(id=id,path=path,sha256=sap.file_sha(f),bytes=f.stat().st_size,media_type={".npz":"application/x-npz",".json":"application/json",".jsonl":"application/x-ndjson"}[f.suffix],provenance_id="p05-candidate",waveform=None))
            q=components[component];q.update(status="PARTIAL",reason="bounded retained-source candidate; quality not independently assessed");q["artifacts"].append(id)
        for k,p in PATHS.items():
            if p in z["artifacts"]:add(k,p,c.ROLES[k][0])
        add("pitch-frames","features/pitch-frames.npz","melody");add("p05-payload","evidence/p05-payload.json","evidence")
        # Describe the actual typed arrays; keep raw F0 and independent masks.
        features={}
        units={"frame":"source-frame","hz":"Hz","f0_hz":"Hz","raw_f0_hz":"Hz","valid":"boolean","raw_valid":"boolean","rms":"linear-full-scale","native_interval":"source-frame","analysis_interval":"16kHz-frame","voiced_coverage":"fraction","descriptor":"grouped-log-power","native_support":"source-frame"}
        for art in arts:
            if not art["path"].endswith(".npz"):continue
            with np.load(d/art["path"],allow_pickle=False) as f:
                features[art["id"]]=dict(arrays={k:dict(shape=list(f[k].shape),dtype=str(f[k].dtype),unit=units[k],axes=["observation"]+(["endpoint"] if k in ("native_interval","analysis_interval","native_support") else ["frequency-group"] if k=="descriptor" else [])) for k in f.files})
        sap.put_json(d/"metadata.json",dict(content_sha256=s,title=None,artist=None,language=None,features=features))
        add("metadata","metadata.json","metadata")
        (d/"evidence/p05-observation.json").write_bytes(obs);add("p05-observation","evidence/p05-observation.json","evidence")
        (d/"evidence/p05-recipe.json").write_bytes(recipe);add("p05-recipe","evidence/p05-recipe.json","evidence")
        src=dict(content_sha256=s,bytes=source.stat().st_size,source_ref="local-admitted:"+alias,decode_recipe_sha256=native.recipe_sha256)
        profile=dict(name="analysis",required=sap.PROFILES["analysis"],retention="REFERENCE_ONLY")
        plan=dict(format="audio-kg-sap-plan/1",canonicalizer="python-json-sorted-v1",source=src,timeline=native.timeline,
                  producer_head=REPLAY_HEAD,producer_manifest_sha256=sap.digest(raw),profile=profile,renderer="sap-md/1",
                  methods={"source-clock":native.recipe_sha256,"p05-candidate":row["recipe_sha256"]},
                  input_pins={"native_clock":native.receipt,"p05_replay":row["result_sha256"],"replay_receipt":sap.digest(raw)},
                  budgets={"feature_interval_frames":z["interval"],"scope":"bounded retained source P05"},contract_pins={n:sap.file_sha(contract/n) for n in CONTRACT})
        sap.put_json(d/"evidence/build-plan.json",plan);add("build-plan","evidence/build-plan.json","evidence")
        desc=dict(format="audio-kg-song-asset/1",source=src,timeline=native.timeline,build=dict(id="0"*64,status="PARTIAL",producer_head=REPLAY_HEAD,
            producer_manifest_sha256=sap.digest(raw),plan_sha256=sap.digest(sap.canonical(plan)),profile_sha256=sap.digest(sap.canonical(profile))),
            rights={k:dict(status="UNKNOWN",receipt_sha256=None) for k in sap.USAGES},components=components,
            provenance=[dict(id="p05-candidate",method="retained source candidate projection and local clock validation",producer_manifest_sha256=sap.digest(raw),model_checkpoint_sha256=None,
                config_sha256=row["recipe_sha256"],input_sha256=[s,row["result_sha256"]],historical_stage=None,external_receipt_sha256=None)],artifacts=arts,acceptedClaims=0)
        rolepaths=dict(PATHS,metadata="metadata.json");roles={k:dict(status="PARTIAL" if rolepaths.get(k) in {a["path"] for a in arts} else "NOT_RUN",
            reason="bounded candidate; independent quality not assessed" if rolepaths.get(k) in {a["path"] for a in arts} else "outside P05 scope",
            artifact_id=k if rolepaths.get(k) in {a["path"] for a in arts} else None,witness_sha256=None) for k in c.ROLES}
        summary=lambda v:dict(summary_md=v,summary_json={})
        sums=dict(package=dict(summary_md="Private bounded P05 candidate; not production or musical truth",summary_json=dict(sap_v2_output=c.output_descriptor(c.profile("analysis",s,{}),roles))),
            components={k:summary(k) for k in components},artifacts={a["id"]:summary(a["path"]) for a in arts})
        parts=[]
        for k in ("notes","activity"):
            for line in (d/PATHS[k]).read_text().splitlines():
                x=json.loads(line);parts.append(dict(id=x["id"],component_key=c.ROLES[k][0],artifact_id=k,label=x["kind"],kind=x["kind"],start_frame=x["start_frame"],end_frame=x["end_frame"],
                    locator_json=dict(kind="record",id=x["id"]),summary_md="bounded candidate",summary_json={},state=x["state"]))
        sap.validate(d,desc,sums,parts,contract,source_path=source,source_clock=native)
        bid=sap.index(d,desc,sums,parts,contract)
        report=c.read_indexed_output(d,None);assert report["status"]=="PARTIAL"
        v2md=c.render_indexed_manifest(d,None)
        db=sap.ro(d/"manifest.sqlite")
        try:
            (d/"manifest.md").write_bytes(sap.render(db));sap.put_json(d/"seal.json",sap.seal_value(d,db))
        finally:db.close()
        seal=sap.file_sha(d/"seal.json");assert sap.verify(d,seal)==bid
        # Keep a separate SAP v2 rendered view outside sealed package inventory.
        (root/(alias+"-v2.md")).write_bytes(v2md)
        # Actual corrupted artifact rejected by full verifier, then restore.
        f=d/"features/pitch.npz";orig=f.read_bytes()
        try:
            f.write_bytes(orig+b"x")
            try:sap.verify(d,seal)
            except ValueError:pass
            else:raise AssertionError("corruption accepted")
        finally:f.write_bytes(orig)
        assert sap.verify(d,seal)==bid
        print(json.dumps(dict(alias=alias,source_sha256=s,local_locator=str(d.relative_to(w)),build_id=bid,seal_sha256=seal,
            native_clock_sha256=sap.digest(sap.canonical(native.receipt)),manifest_sqlite_sha256=sap.file_sha(d/"manifest.sqlite"),
            manifest_md_sha256=sap.file_sha(d/"manifest.md"),v2_markdown_sha256=sap.digest(v2md),indexed_artifacts=len(arts),parts=len(parts),
            status=report["status"],missing_required=report["missing_required"],validate="PASS",verify="PASS",corrupt_rejected=True,
            wall_seconds=time.monotonic()-t,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,acceptedClaims=0)),flush=True)
    print("P05_REAL_SOURCE_LOCAL_SEAL_2_OF_2",flush=True)
if __name__=="__main__":run(*(pathlib.Path(x) for x in sys.argv[1:]))
