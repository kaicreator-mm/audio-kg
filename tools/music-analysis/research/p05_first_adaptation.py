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
    import pipeline_v2_stem_features as stage
    D=repo/"docs/architecture/v020/sap-v2";ev={}
    for f in evdir.iterdir():
        raw=f.read_bytes();ev[hashlib.sha256(raw).hexdigest()]=raw
    frag=[]
    for name in ("R02BI-MODULE-REGISTRY.json","R02BI-MODULE-REGISTRY-V2.json","P02-MODULE-REGISTRY.json","P04-MODULE-REGISTRY.json","P03-MODULE-REGISTRY.json","P04-MODULE-REGISTRY-V4.json"):
        raw=(D/name).read_bytes();frag.append((raw,hashlib.sha256(raw).hexdigest()))
    binding=bindings.bind(frag,list(stage.REQUIRED.items()),read_asset=lambda p:(repo/p).read_bytes(),read_evidence=ev.__getitem__,
                          authorize=lambda r:json.loads(r)["scope"]=="ADAPTATION_EVALUATION_ONLY")
    bh=stage.digest(binding);nh="69e87325df369984448ca0bbc3548f1365ce8b9d04764cd356bb0ce45df7118d"
    import tempfile,resource
    outroot=pathlib.Path(tempfile.mkdtemp(prefix="sap-v2-p05-first-",dir=w))
    req=json.loads((d/"arm/phase-prepare/request.json").read_bytes())
    for row in json.loads((D/"P03-CONSUMER-HANDOFF-RESULT.json").read_bytes())["rows"]:
        t=time.monotonic();track=row["alias"];source=req["inputs"][track]["source"];assert source["sha256"] in allowed
        m=next(f for f in files if f["sha256"]==source["sha256"])
        path=old/"sources"/m["file"];assert path.resolve().parent==(old/"sources").resolve() and sha(path)==source["sha256"]
        raw=(D/("P03-DELIVERY-"+track[-2:]+".json")).read_bytes();pin=stage.digest(raw)
        hand=row["raw"].encode();hh=row["sha256"];z=json.loads(hand);N=z["clock"]["sample_rate_hz"]*8
        auth=lambda h,r:h==pin and r["source_sha256"]==source["sha256"]
        region=lambda h,obj,role,a,b:obj["source_sha256"]==source["sha256"] and role in ("vocals","bass","drums","other") and (a,b)==(0,N)
        args=dict(authorize=auth,authorize_region=region,authorize_adaptation=lambda h,b,n,s,a,z:(h,b,n,s,a,z)==(hh,bh,nh,source["sha256"],0,N))
        result,assets=stage.analyze(d/"arm",raw,pin,hand,hh,binding,bh,ev[nh],nh,0,N,**args)
        v=json.loads(result);assert len(v["vocal_windows"])==8 and len(v["activity"])==4
        dest=outroot/track;dest.mkdir(mode=0o700)
        for k,x in assets.items():
            p=dest/k;p.parent.mkdir(parents=True,exist_ok=True,mode=0o700);p.write_bytes(x);assert sha(p)==v["arrays"][k]["sha256"]
        (dest/"observation.json").write_bytes(result)
        try:stage.analyze(d/"arm",raw,pin,hand,hh,binding,bh,ev[nh],nh,0,N,**dict(args,authorize_adaptation=lambda *a:False))
        except ValueError as e:assert str(e)=="P05 adaptation authority"
        else:raise AssertionError("authority accepted")
        print(json.dumps(dict(alias=track,raw=result.decode(),sha256=stage.digest(result),binding=binding.decode(),local_locator=str(dest.relative_to(w)),wall_seconds=time.monotonic()-t,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024),allow_nan=False),flush=True)
    print("P05_FIRST_ADAPTATION_2_OF_2",flush=True)
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:]))
