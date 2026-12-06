"""Actual staged consumer test; not a production publication."""
import json,sqlite3,sys,tempfile,wave
from pathlib import Path
import numpy as np
import sap,sap_v2_contract as c
from song_assets import p05_feature_payload as p,p05_sap_projection as bridge
from music_algorithms import local_voicing

def run(root):
    specs={"vocals":("vocadito_ref/Audio/vocadito_30.wav","ce2128d9bfcd434a9c1507d1f2fcd504677e0b1e0fb5fe8bbe07406158df144f"),"bass":("00_BN1-129-Eb_solo_mic.wav","2a6057d0485d8ee2f4a04175ee085d610c0f7a13194e083b13ce803bec091d43"),"drums":("01_BN1-129-Eb_solo_mic.wav","76330537c6a88df56c7e338da9dd81d84cbf7f3a5ae7cd1b32a663bded6b76b4"),"other":("03_BN3-119-G_solo_mic.wav","363ecc7d9a3817fb48e20a81889021734f6c1070a106131a8c132868a37be057")}
    tracks={}
    for k,(n,h) in specs.items():
        f=root/n;assert bridge.digest(f.read_bytes())==h
        with wave.open(str(f),"rb") as w:
            assert (w.getnchannels(),w.getsampwidth(),w.getframerate())==(1,2,44100);w.setpos(44100)
            tracks[k]=np.frombuffer(w.readframes(8*44100),dtype="<i2").astype("<f4")[:,None]/32768
    a,b,R=44100,396900,44100
    raw,assets=p.build(tracks,R,a,b,minimum_rms=1/32768,voicing_policy=local_voicing.POLICY)
    source=np.concatenate([np.zeros((a,1),dtype="<f4"),sum(tracks.values())]).astype("<f4").tobytes()
    s=bridge.digest(source);h=bridge.digest(raw);clock=dict(sample_rate_hz=R,frame_count=b,source_channels=1)
    kw=dict(payload_sha=h,source_sha=s,clock=clock,provenance_id="p05-candidate",record_schema=json.loads((root/"contract/records.schema.json").read_text()),authorize=lambda src,pin,t,v:(src,pin,t,v)==(s,h,clock,[a,b]))
    out,events=bridge.project(raw,assets,**kw)
    rejected=0
    for bad,opts in [(assets,dict(kw,authorize=lambda *a:False)),(dict(assets,**{"features/pitch-frames.npz":b"bad"}),kw),(assets,dict(kw,clock=dict(clock,frame_count=b-1)))]:
        try:bridge.project(raw,bad,**opts)
        except ValueError:rejected+=1
        else:raise AssertionError("invalid projection accepted")
    with tempfile.TemporaryDirectory(dir=root) as td:
        d=Path(td)
        for path,data in out.items():
            f=d/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data)
        (d/"metadata.json").write_text(json.dumps(dict(content_sha256=s,title="Constructed public recording fixture")))
        paths={"pitch":"features/pitch.npz","timbre":"features/timbre.npz","notes":"events/notes.jsonl","activity":"events/activity.jsonl"}
        roles={k:dict(status="PARTIAL" if paths.get(k) in out else "NOT_RUN",reason="bounded candidate fixture" if paths.get(k) in out else "not executed",artifact_id=k if paths.get(k) in out else None,witness_sha256=None) for k in c.ROLES}
        plan=c.profile("analysis",s,{})
        components={k:dict(status="NOT_RUN",reason="not executed",artifacts=[]) for k in c.COMPONENTS};arts=[]
        def add(id,path,component):
            f=d/path;arts.append(dict(id=id,path=path,sha256=sap.file_sha(f),bytes=f.stat().st_size,media_type={".npz":"application/x-npz",".json":"application/json",".jsonl":"application/x-ndjson"}[f.suffix],provenance_id="p05-candidate"))
            q=components[component];q.update(status="PARTIAL",reason="bounded candidate fixture");q["artifacts"].append(id)
        for k,path in paths.items():
            if path in out:add(k,path,c.ROLES[k][0])
        add("pitch-frames","features/pitch-frames.npz","melody");add("p05-payload","evidence/p05-payload.json","evidence");add("fixture-metadata","metadata.json","metadata")
        desc=dict(format="audio-kg-song-asset/1",source=dict(content_sha256=s,bytes=len(source),source_ref="constructed-float32-fixture",decode_recipe_sha256=bridge.digest(b"constructed PCM fixture")),timeline=clock,build=dict(status="PARTIAL",producer_head="fa382edb9e0f237c450339ff95ea55ee315fc703",producer_manifest_sha256=h,plan_sha256=bridge.digest(c.canonical(plan)),profile_sha256=bridge.digest(c.canonical(plan))),rights={u:dict(status="UNKNOWN",receipt_sha256=None) for u in c.USAGES},components=components,provenance=[dict(id="p05-candidate",method="bounded fixture projection")],artifacts=arts)
        summary=lambda v:dict(summary_md=v,summary_json={})
        sums=dict(package=dict(summary_md="Staged candidate fixture, not a seal",summary_json=dict(sap_v2_output=c.output_descriptor(plan,roles))),components={k:summary(k) for k in components},artifacts={x["id"]:summary(x["path"]) for x in arts})
        parts=[]
        for kind,rows in events.items():
            aid="notes" if kind=="note" else "activity"
            for row in rows:parts.append(dict(id=row["id"],component_key=c.ROLES[aid][0],artifact_id=aid,label=row["kind"],kind=row["kind"],start_frame=row["start_frame"],end_frame=row["end_frame"],locator_json=dict(kind="record",id=row["id"]),summary_md="candidate fixture",summary_json={},state=row["state"]))
        build=sap.index(d,desc,sums,parts,root/"contract")
        report=c.read_indexed_output(d,None);assert report["status"]=="PARTIAL"
        assert all(report["roles"][k]["status"]=="PARTIAL" for k in paths if paths[k] in out)
        md=c.render_indexed_manifest(d,None);assert b"Staged coverage: PARTIAL" in md
        (d/"manifest.md").write_bytes(md)
        with sqlite3.connect(d/"manifest.sqlite") as db:
            assert db.execute("SELECT count(*) FROM part").fetchone()[0]==len(parts)
            assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        f=d/"features/pitch.npz";original=f.read_bytes();f.write_bytes(original+b"x")
        try:c.read_indexed_output(d,None)
        except ValueError:rejected+=1
        else:raise AssertionError("consumer accepted corrupted asset")
        f.write_bytes(original)
        result=dict(scope="constructed public-recording fixture; staged index only, no sap.validate/publish/seal",source_sha256=s,payload_sha256=h,build_id=build,assets={k:dict(bytes=len(v),sha256=bridge.digest(v)) for k,v in out.items()},notes=len(events.get("note",[])),activity=len(events["activity"]),parts=len(parts),indexed_artifacts=len(arts),role_status=report["status"],missing_required=report["missing_required"],markdown_bytes=len(md),markdown_sha256=bridge.digest(md),negative_tests=rejected,acceptedClaims=0)
        assert rejected==4
        (root/"p05_sap_projection_result.json").write_text(json.dumps(result,sort_keys=True));print(json.dumps(result),flush=True)
if __name__=="__main__":run(Path(sys.argv[1]))
