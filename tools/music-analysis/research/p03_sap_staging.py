import hashlib,json,pathlib,sys,time
import pipeline_v2_intent as p
import pipeline_v2_prepare as prep
import pipeline_v2_separation as sep
import pipeline_v2_stem_assets as assets
import scoped_module_binding as bindings
import scoped_adaptation as adaptation
import scoped_delivery as delivery
from r01i_retained_readback import PINS,sha
PP={"request":"616fef6e10af7deb391626677f0233243abf65281b9b1ac9dd242d2e6237aa9d","child-result":"95d1caacecd94c72e4c6c2672a482e8b5e80deee2976af02b1be72ece6241604"}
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
    fragments=[]
    for n in ("R01I-MODULE-REGISTRY.json","R01I-MODULE-REGISTRY-V2.json","P03-MODULE-REGISTRY.json"):
        raw=(repo/"docs/architecture/v020/sap-v2"/n).read_bytes();fragments.append((raw,hashlib.sha256(raw).hexdigest()))
    binding=bindings.bind(fragments,list(sep.REQUIRED.items()),read_asset=lambda path:(repo/path).read_bytes(),
        read_evidence=lambda h:(evdir/h).read_bytes(),authorize=lambda raw:json.loads(raw)["scope"]=="ADAPTATION_EVALUATION_ONLY")
    h=hashlib.sha256(binding).hexdigest()
    recipe=adaptation.recipe("demucs",binding,h,authorize=lambda r:json.loads(r)["scope"]=="ADAPTATION_EVALUATION_ONLY")
    rh=adaptation.digest(recipe)
    req=json.loads((d/"arm/phase-prepare/request.json").read_bytes())
    for track,row in sorted(req["inputs"].items()):
        t=time.monotonic();m=next(f for f in files if f["sha256"]==row["source"]["sha256"])
        path=old/"sources"/m["file"];assert path.resolve().parent==(old/"sources").resolve()
        source=p.source_identity(path,m["sha256"],m["id"],{})
        auth=lambda s:s==source and s["content_sha256"] in allowed
        raw,x=prep.prepare(path,source,duration="long-360",authorize=auth)
        anchor=hashlib.sha256(raw).hexdigest();clock=json.loads(raw)["clock"];end=min(clock["frame_count"],20*clock["sample_rate_hz"])
        args=dict(authorize_source=auth,authorize_adaptation=lambda b,s,a,z:b==binding and s==source and (a,z)==(0,end),
                  authorize_receipts=lambda pins,req:pins==PINS and set(req["inputs"])==set(("admitted-01","admitted-02")))
        observation=sep.analyze(d/"arm",path,source,raw,anchor,track,PP,PINS,0,end,binding,h,**args)
        got=json.loads(observation)
        oh=hashlib.sha256(observation).hexdigest()
        sa=assets.make(observation,oh,d/"arm",authorize=lambda pin,z:pin==oh and z["source_sha256"]==source["content_sha256"])
        ah=hashlib.sha256(sa).hexdigest()
        plan=assets.sap_handoff(sa,ah,d/"arm",authorize=lambda pin,z:pin==ah and z["source_sha256"]==source["content_sha256"])
        v=json.loads(plan)
        decision=adaptation.receipt(recipe,rh,observation,oh,handoff=plan,handoff_sha=adaptation.digest(plan),authorize=lambda r:json.loads(r)["production_eligible"] is False)
        bundle=delivery.make(binding,recipe,observation,decision,handoff=plan,manifest=sa,authorize=lambda pin,r:r["source_sha256"]==source["content_sha256"] and not r["production_eligible"])
        bh=adaptation.digest(bundle)
        assert delivery.verify(bundle,bh,authorize=lambda pin,r:pin==bh and r["source_sha256"]==source["content_sha256"])["observation"]==observation
        try:delivery.verify(bundle,bh,authorize=lambda *a:False)
        except ValueError as e:assert str(e)=="delivery current authority"
        else:raise AssertionError("delivery authority accepted")
        print(json.dumps(dict(archive="P03",alias=track,sha256=bh,raw=bundle.decode()),ensure_ascii=False),flush=True)
        assert json.loads(decision)["roles"]=={k:"PARTIAL" for k in v["roles"]}
        try:adaptation.receipt(recipe,rh,observation,oh,handoff=plan,handoff_sha=adaptation.digest(plan),authorize=lambda _:False)
        except ValueError as e:assert str(e)=="adaptation receipt authority"
        else:raise AssertionError("receipt authority accepted")
        print(json.dumps(dict(track=track,recipe_sha256=rh,receipt=json.loads(decision),receipt_sha256=adaptation.digest(decision)),allow_nan=False),flush=True)
        assert v["status"]=="PARTIAL" and len(v["artifacts"])==4 and all(z["status"]=="PARTIAL" for z in v["roles"].values())
        assert {z["path"] for z in v["artifacts"]}=={"audio/"+k+".wav" for k in ("bass","vocals","drums","other")}
        try:assets.sap_handoff(sa,ah,d/"arm",authorize=lambda *a:False)
        except ValueError as e:assert str(e)=="stem staging authority"
        else:raise AssertionError("staging authority accepted")
        print(json.dumps(dict(track=track,staging_plan_sha256=hashlib.sha256(plan).hexdigest(),roles=v["roles"],artifacts=len(v["artifacts"]),status=v["status"])),flush=True)
        assert len(got["stem_assets"])==4 and got["reference_quality"]=="NOT_ASSESSED" and got["acceptedClaims"]==0
        try:sep.analyze(d/"arm",path,source,raw,anchor,track,PP,PINS,0,end,binding,h,**dict(args,authorize_adaptation=lambda *a:False))
        except ValueError as e:assert str(e)=="separation adaptation authority"
        else:raise AssertionError("authority accepted")
        print(json.dumps(dict(track=track,clock=clock,interval=got["interval"],diagnostics=got["diagnostics"],stem_observations=got["stem_observations"],binding_sha256=h,wall_seconds=time.monotonic()-t)),flush=True)
    print("P03_SAP_STAGING_2_OF_2",flush=True)
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:]))
