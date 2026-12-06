"""Local-only replay of the two previously admitted P05 regions.

For the owning authorized execution environment only. No dispatch, model
initialization, remote upload, production grant or publication. Keep full
results local; stdout reports only scoped hashes/counts/costs.
"""
import hashlib,json,pathlib,sys,time,tempfile,resource
import scoped_module_binding as bindings
import scoped_delivery as delivery
import sap_v2_contract as c
from song_assets import p05_authorized_candidate as stage
from music_algorithms import local_voicing
from retained_separation import sha

REGISTRY_SHA="d1f777e6dc0fb1f7e344f0e88153b6b09378025ed431f72c1ac5ffbd6f387b40"
BINDING_SHA="3bc7d833dcadaaa38be42b1aaf2f5f77d4b2c27283148c5c69df899bbd872965"
OLD_BINDING_SHA="0a906e28cccf51a3b94f5b7ddb42e269a10effb2bbe8638c67f048bc0379398b"
HANDOFF={"admitted-01":"23c8823df649bd4b0d8f38de26bcc61f6040e359d8c948c25c9b5cba2b51807f",
         "admitted-02":"273d78fef4e7ea305c143d4814e14051ad63ff31fe334c8c4663ab11b439b2bc"}
PRIOR={"admitted-01":"5807a775c8052aeb59b7cba4b61fe9c760cd0458aeff2b33f99b662c55b0a249",
       "admitted-02":"f297d729e97751645db8ed6bff1785cc535782375d7c78a531e5aaa1497ccb84"}
def main(w,repo,evdir):
    old=w/"t05-execution-7408431366";d=w/"t05-redispatch-7413398464"
    assert sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895"
    assert sha(w/"t05-live-candidate-7f8ca05.private.json")=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5"
    a=json.loads((old/"authenticated-comment.json").read_bytes())
    assert a["id"]==7408431366 and a["login"]=="kaicreator-mm" and hashlib.sha256(a["body"].encode()).hexdigest()=="67e7b59cd11f3bca2789cf276ef67095a30f1e19f777f672b96df04c01a244a0"
    assert "decision=ACCEPT_SCOPED_TWO_REAL_SONG_EXECUTION_ADMISSION" in a["body"]
    assert (d/"authority.txt").read_text().startswith("owner redispatch #236/7413398464")
    allowed={s["sha256"] for s in json.loads((w/"t05-live-candidate-7f8ca05.private.json").read_bytes())["sources"]}
    files=json.loads((old/"sources/manifest.json").read_bytes())["files"]
    assert len(files)==len(allowed)==2 and {f["sha256"] for f in files}==allowed
    D=repo/"docs/architecture/v020/sap-v2";ev={}
    for f in evdir.iterdir():
        raw=f.read_bytes();ev[stage.digest(raw)]=raw
    frag=[]
    for name in ("R02BI-MODULE-REGISTRY.json","R02BI-MODULE-REGISTRY-V2.json","P02-MODULE-REGISTRY.json","P04-MODULE-REGISTRY.json","P03-MODULE-REGISTRY.json","P04-MODULE-REGISTRY-V4.json"):
        raw=(D/name).read_bytes();frag.append((raw,stage.digest(raw)))
    kw=dict(read_asset=lambda p:(repo/p).read_bytes(),read_evidence=ev.__getitem__,
            authorize=lambda r:json.loads(r)["scope"]=="ADAPTATION_EVALUATION_ONLY" and json.loads(r)["acceptedClaims"]==0)
    legacy=bindings.bind(frag,list(stage.REQUIRED.items()),**kw);lh=stage.digest(legacy)
    assert lh==OLD_BINDING_SHA
    reg=(D/"P05-CANDIDATE-MODULE-REGISTRY.json").read_bytes()
    assert stage.digest(reg)==REGISTRY_SHA
    candidate=bindings.bind([(reg,REGISTRY_SHA)],list(stage.CANDIDATES.items()),**kw);ch=stage.digest(candidate)
    assert ch==BINDING_SHA and candidate==(D/"P05-CANDIDATE-SCOPED-BINDING.json").read_bytes()
    negative=ev[stage.NEGATIVE];schema=(repo/"docs/architecture/v020/song-assets/records.schema.json").read_bytes();sh=stage.digest(schema)
    req=json.loads((d/"arm/phase-prepare/request.json").read_bytes())
    prior={r["alias"]:r for r in json.loads((D/"P05-FIRST-ADAPTATION-RESULT.json").read_bytes())["rows"]}
    handoffs=json.loads((D/"P03-CONSUMER-HANDOFF-RESULT.json").read_bytes())["rows"]
    assert set(prior)==set(HANDOFF)=={r["alias"] for r in handoffs}
    prepared=[]
    # Preflight both sources before any candidate computation or output.
    for row in handoffs:
        track=row["alias"];source=req["inputs"][track]["source"]["sha256"];assert source in allowed
        m=next(f for f in files if f["sha256"]==source)
        path=old/"sources"/m["file"];assert path.resolve().parent==(old/"sources").resolve() and sha(path)==source
        pr=prior[track];raw_prior=pr["raw"].encode();assert stage.digest(raw_prior)==pr["sha256"]==PRIOR[track]
        previous=json.loads(raw_prior);assert previous["source_sha256"]==source and previous["acceptedClaims"]==0
        raw=(D/("P03-DELIVERY-"+track[-2:]+".json")).read_bytes();pin=stage.digest(raw)
        hand=row["raw"].encode();hh=row["sha256"];assert stage.digest(hand)==hh==HANDOFF[track]
        z=json.loads(hand);N=z["clock"]["sample_rate_hz"]*8
        assert z["source_sha256"]==source and z["delivery_sha256"]==pin and previous["interval"]==[0,N] and previous["clock"]==z["clock"]
        auth=lambda h,r,p=pin,s=source:h==p and r["source_sha256"]==s
        b=delivery.verify(raw,pin,authorize=auth);mh=stage.digest(b["stem_manifest"])
        recipe=stage.recipe(source=source,clock=z["clock"],interval=[0,N],delivery_sha=pin,handoff_sha=hh,
            legacy_sha=lh,candidate_sha=ch,negative_sha=stage.NEGATIVE,schema_sha=sh,voicing_policy=local_voicing.POLICY)
        prepared.append((track,source,raw,pin,hand,hh,z,N,auth,mh,recipe,previous))
    outroot=pathlib.Path(tempfile.mkdtemp(prefix="sap-v2-p05-candidate-",dir=w))
    for track,source,raw,pin,hand,hh,z,N,auth,mh,recipe,previous in prepared:
        t=time.monotonic()
        region=lambda h,obj,role,a,b:h==mh and obj["source_sha256"]==source and obj["clock"]==z["clock"] and role in stage.ROLES and (a,b)==(0,N)
        rh=stage.digest(recipe)
        result,used,assets=stage.analyze(d/"arm",raw,pin,hand,hh,legacy,lh,candidate,ch,negative,stage.NEGATIVE,schema,sh,0,N,
            voicing_policy=local_voicing.POLICY,authorize=auth,authorize_region=region,authorize_recipe=lambda r:r==recipe,
            authorize_payload=lambda h,s,p,t,v:h==rh and s==source and c.pin(p) and t==z["clock"] and v==[0,N])
        v=json.loads(result);assert used==recipe and v["acceptedClaims"]==0 and v["status"]=="PARTIAL"
        dest=outroot/track;dest.mkdir(mode=0o700)
        for k,x in assets.items():
            f=dest/k;f.parent.mkdir(parents=True,exist_ok=True,mode=0o700);f.write_bytes(x)
            assert sha(f)==v["artifacts"][k]["sha256"]
        (dest/"observation.json").write_bytes(result);(dest/"recipe.json").write_bytes(used)
        p=json.loads(assets["evidence/p05-payload.json"])
        # Exact activity parity against original same source, same native region.
        for role,rows in p["activity"].items():
            old_rows=previous["activity"][role]
            for i,x in enumerate(rows):
                for key,legacy_key in (("start_frame","start_frame"),("end_frame","end_frame"),("rms","rms_linear"),("peak","peak_linear"),("samples_above_full_scale","samples_above_full_scale")):
                    assert x[key]==old_rows[legacy_key][i],(track,role,key)
        print(json.dumps(dict(alias=track,local_locator=str(dest.relative_to(w)),source_sha256=source,recipe_sha256=rh,
            result_sha256=stage.digest(result),payload_sha256=v["payload_sha256"],artifacts=v["artifacts"],counts=v["counts"],
            raw_f0_frames=sum(f.get("raw_valid",f["valid"]) for f in p["frames"]),filtered_f0_frames=sum(f["valid"] for f in p["frames"]),
            pitch_windows=sum(x["pitch_valid"] for x in p["windows"]),timbre_windows=sum(x["descriptor_valid"] for x in p["windows"]),
            activity_parity=True,wall_seconds=time.monotonic()-t,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            reference_quality="NOT_ASSESSED",acceptedClaims=0),allow_nan=False),flush=True)
    print("P05_CANDIDATE_REPLAY_2_OF_2",flush=True)
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:]))
