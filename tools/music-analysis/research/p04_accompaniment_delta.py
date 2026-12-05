import hashlib,json,pathlib,sys,tempfile,time
import numpy as np
import pipeline_v2_intent as p
import pipeline_v2_prepare as prep
import pipeline_v2_pcm as pcm
import pipeline_v2_mix_features as mix
import scoped_module_binding as bindings
import pipeline_v2_separation as sep
import pipeline_v2_stem_assets as assets
import pipeline_v2_accompaniment as accomp
from r01i_retained_readback import PINS
PP={"request":"616fef6e10af7deb391626677f0233243abf65281b9b1ac9dd242d2e6237aa9d","child-result":"95d1caacecd94c72e4c6c2672a482e8b5e80deee2976af02b1be72ece6241604"}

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
    fragments=[]
    for n in ("R01I-MODULE-REGISTRY.json","R01I-MODULE-REGISTRY-V2.json","P03-MODULE-REGISTRY.json"):
        data=(repo/"docs/architecture/v020/sap-v2"/n).read_bytes();fragments.append((data,pcm.digest(data)))
    sb=bindings.bind(fragments,list(sep.REQUIRED.items()),read_asset=lambda path:(repo/path).read_bytes(),
        read_evidence=lambda h:(evdir/h).read_bytes(),authorize=lambda raw:json.loads(raw)["scope"]=="ADAPTATION_EVALUATION_ONLY")
    sh=pcm.digest(sb)
    req=json.loads((d/"arm/phase-prepare/request.json").read_bytes())
    tracks={v["source"]["sha256"]:k for k,v in req["inputs"].items()}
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
            sr=sep.analyze(d/"arm",path,source,raw,h,tracks[source["content_sha256"]],PP,PINS,0,end,sb,sh,
                 authorize_source=auth,authorize_adaptation=lambda b,s,a,z:b==sb and s==source and (a,z)==(0,end),
                 authorize_receipts=lambda pins,req:pins==PINS and set(req["inputs"])=={"admitted-01","admitted-02"})
            sa=assets.make(sr,pcm.digest(sr),d/"arm",authorize=lambda pin,z:pin==pcm.digest(sr) and z["source_sha256"]==source["content_sha256"])
            ah=pcm.digest(sa)
            def read(role,a,z):
                return assets.read_region(sa,ah,d/"arm",role,a,z,authorize=lambda pin,obj,k,u,v:pin==ah and obj["source_sha256"]==source["content_sha256"] and k in ("bass","other","drums","vocals") and 0<=u<v<=end)
            for role in ("bass","other","drums","vocals"):
                x0,m0=read(role,123,8123)
                assert x0.shape==(8000,2) and m0["mapping"]=="NATIVE_GEOMETRY_ONLY"
            try:assets.read_region(sa,ah,d/"arm","bass",0,100,authorize=lambda *a:False)
            except ValueError as e:assert str(e)=="stem read authority"
            else:raise AssertionError("stem read authority accepted")
            t0=time.monotonic()
            result=json.loads(accomp.compare(observed,pcm.digest(observed),sa,ah,authorize=lambda mh,st,a,b:mh==pcm.digest(observed) and st==ah,read_region=read))
            assert result["state"]=="OBSERVED"
            from collections import Counter
            print(json.dumps(dict(alias=i,stem_asset_sha256=ah,playable_regions=4,comparison=result,
                relations=dict(Counter(z["relation"] for z in result["windows"])),supplement_seconds=time.monotonic()-t0)),flush=True)
            try:accomp.compare(observed,pcm.digest(observed),sa,ah,authorize=lambda *a:False,read_region=read)
            except ValueError as e:assert str(e)=="comparison authority"
            else:raise AssertionError("comparison authority accepted")
            assert got["acceptedClaims"]==0 and got["interval"]==[0,end]
            assert got["status"] in ("OBSERVED","PARTIAL")
            if got["status"]=="OBSERVED":
                assert got["chords"][0]["start_frame"]==0 and got["chords"][-1]["end_frame"]==end
                assert all(a["end_frame"]==b["start_frame"] for a,b in zip(got["chords"],got["chords"][1:]))
                assert got["beat_truth"]==got["chord_truth"]=="NOT_ASSESSED"
            try:mix.analyze(tmp,path,raw,h,rr,pcm.digest(rr),source,0,end,binding,bh,**dict(args,authorize_adaptation=lambda *a:False))
            except ValueError as e:assert str(e)=="mix adaptation authority"
            else:raise AssertionError("authority accepted")
            print(json.dumps(dict(alias=i,clock=clock,interval=got["interval"],status=got["status"],route=got["route"],reason=got["reason"],beats=len(got["beats"]),windows=len(got["chords"]),labeled=sum(z["label"] is not None for z in got["chords"]),feature=got["feature"],projection=got["projection"],binding_sha256=bh,wall_seconds=time.monotonic()-t)),flush=True)
    print("P03_P04_OPTIONAL_CONSUMER_2_OF_2",flush=True)
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:]))
