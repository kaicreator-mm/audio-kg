import hashlib,json,pathlib,sys,tempfile,time
import numpy as np
import pipeline_v2_intent as p
import pipeline_v2_prepare as prep
import pipeline_v2_pcm as pcm
import pipeline_v2_mix_features as mix
import scoped_module_binding as bindings
import scoped_adaptation as adaptation
import scoped_delivery as delivery
import mix_event_delivery as normalized

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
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
    for n in ("R02AI-MODULE-REGISTRY.json","R02AI-MODULE-REGISTRY-V2.json","P04-MODULE-REGISTRY.json","P04-MODULE-REGISTRY-V3.json"):
        raw=(repo/"docs/architecture/v020/sap-v2"/n).read_bytes();fragments.append((raw,hashlib.sha256(raw).hexdigest()))
    binding=bindings.bind(fragments,list(mix.REQUIRED.items()),read_asset=lambda path:(repo/path).read_bytes(),
        read_evidence=lambda h:(evdir/h).read_bytes(),authorize=lambda raw:json.loads(raw)["scope"]=="ADAPTATION_EVALUATION_ONLY")
    bh=pcm.digest(binding)
    recipe=adaptation.recipe("mix_cpu",binding,bh,authorize=lambda r:json.loads(r)["scope"]=="ADAPTATION_EVALUATION_ONLY")
    rh=adaptation.digest(recipe)
    with tempfile.TemporaryDirectory(prefix="audio-p04-") as tmp:
        for i,m in enumerate(files,1):
            t=time.monotonic();path=old/"sources"/m["file"];assert path.resolve().parent==(old/"sources").resolve()
            source=p.source_identity(path,m["sha256"],m["id"],{})
            auth=lambda s:s==source and s["content_sha256"] in allowed
            raw,x=prep.prepare(path,source,duration="long-360",authorize=auth)
            h=pcm.digest(raw);clock=json.loads(raw)["clock"];end=min(clock["frame_count"],20*clock["sample_rate_hz"])
            receipt=pcm.persist(tmp,raw,x,h,source)
            shared=pcm.restore(tmp,receipt,pcm.digest(receipt),raw,h,source,path,authorize=auth)
            rr,y=pcm.resample(tmp,raw,shared,h,source,22050,authorize=auth)
            args=dict(authorize_source=auth,authorize_adaptation=lambda b,s,a,z:b==binding and s==source and (a,z)==(0,end))
            observed=mix.analyze(tmp,path,raw,h,rr,pcm.digest(rr),source,0,end,binding,bh,**args)
            got=json.loads(observed)
            oh=adaptation.digest(observed)
            decision=adaptation.receipt(recipe,rh,observed,oh,authorize=lambda r:json.loads(r)["production_eligible"] is False)
            bundle=delivery.make(binding,recipe,observed,decision,authorize=lambda pin,r:r["source_sha256"]==source["content_sha256"] and not r["production_eligible"])
            dh=adaptation.digest(bundle)
            assert delivery.verify(bundle,dh,authorize=lambda pin,r:pin==dh and r["source_sha256"]==source["content_sha256"])["observation"]==observed
            schema=json.loads((repo/"docs/architecture/v020/song-assets/records.schema.json").read_bytes())
            ev=normalized.events(bundle,dh,schema,authorize=lambda pin,r:pin==dh and r["source_sha256"]==source["content_sha256"])
            print(json.dumps(dict(archive="P04",alias=i,sha256=dh,raw=bundle.decode(),event_sha256=adaptation.digest(ev),event_raw=ev.decode()),ensure_ascii=False),flush=True)
            assert json.loads(decision)["roles"]=={k:"PARTIAL" for k in ("acoustic","beats","chords","sections")}
            try:adaptation.receipt(recipe,rh,observed,oh,authorize=lambda _:False)
            except ValueError as e:assert str(e)=="adaptation receipt authority"
            else:raise AssertionError("receipt authority accepted")
            print(json.dumps(dict(alias=i,recipe_sha256=rh,receipt=json.loads(decision),receipt_sha256=adaptation.digest(decision)),allow_nan=False),flush=True)
            assert got["acceptedClaims"]==0 and got["interval"]==[0,end]
            assert got["status"] in ("OBSERVED","PARTIAL")
            if got["status"]=="OBSERVED":
                assert got["chords"][0]["start_frame"]==0 and got["chords"][-1]["end_frame"]==end
                assert all(a["end_frame"]==b["start_frame"] for a,b in zip(got["chords"],got["chords"][1:]))
                assert got["beat_truth"]==got["chord_truth"]=="NOT_ASSESSED"
            if got["status"]=="OBSERVED":
                z=got["structure"]
                assert z["section_truth"]=="NOT_ASSESSED" and z["blocks"][0]["interval"][0]==0 and z["blocks"][-1]["interval"][1]==end
                assert all(a["interval"][1]==b["interval"][0] for a,b in zip(z["blocks"],z["blocks"][1:]))
                assert all(0<v["frame"]<end for v in z["boundaries"])
                assert all(0<=v["a"][0]<v["a"][1]<=v["b"][0]<v["b"][1]<=end for v in z["repetition_pairs"])
                print(json.dumps(dict(alias=i,structure=z,feature_sha256=got["feature"]["sha256"]),allow_nan=False),flush=True)
            try:mix.analyze(tmp,path,raw,h,rr,pcm.digest(rr),source,0,end,binding,bh,**dict(args,authorize_adaptation=lambda *a:False))
            except ValueError as e:assert str(e)=="mix adaptation authority"
            else:raise AssertionError("authority accepted")
            print(json.dumps(dict(alias=i,clock=clock,interval=got["interval"],status=got["status"],route=got["route"],reason=got["reason"],beats=len(got["beats"]),windows=len(got["chords"]),labeled=sum(z["label"] is not None for z in got["chords"]),feature=got["feature"],projection=got["projection"],binding_sha256=bh,wall_seconds=time.monotonic()-t)),flush=True)
    print("P04_SHARED_STRUCTURE_2_OF_2",flush=True)
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:]))
