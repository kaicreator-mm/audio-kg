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
    import p03_consumer_handoff as handoff
    D=repo/"docs/architecture/v020/sap-v2"
    reg=(D/"P03-MODULE-REGISTRY-V2.json").read_bytes()
    evidence=(D/"P03-NATIVE-ASSET-DELTA-RESULT.json").read_bytes()
    evhash=hashlib.sha256(evidence).hexdigest()
    bind=bindings.bind([(reg,hashlib.sha256(reg).hexdigest())],[("CAP-P03-ALIGNMENT@1","IMPL-P03-ALIGNMENT@1")],
       read_asset=lambda p:(repo/p).read_bytes(),read_evidence=lambda h:evidence if h==evhash else None,
       authorize=lambda r:json.loads(r)["scope"]=="ADAPTATION_EVALUATION_ONLY")
    bh=hashlib.sha256(bind).hexdigest()
    req=json.loads((d/"arm/phase-prepare/request.json").read_bytes())
    for row in json.loads(evidence)["rows"]:
        track=row["alias"];m=req["inputs"][track]["source"];assert m["sha256"] in allowed
        src=next(f for f in files if f["sha256"]==m["sha256"])
        path=old/"sources"/src["file"];assert path.resolve().parent==(old/"sources").resolve() and sha(path)==m["sha256"]
        raw=(D/("P03-DELIVERY-"+track[-2:]+".json")).read_bytes()
        pin=hashlib.sha256(raw).hexdigest();auth=lambda h,r:h==pin and r["source_sha256"]==m["sha256"]
        args=dict(authorize=auth,authorize_receipts=lambda pins,req:pins==PINS and set(req["inputs"])=={"admitted-01","admitted-02"})
        result=handoff.make(d/"arm",raw,pin,row["raw"].encode(),row["sha256"],bind,bh,track,**args)
        z=json.loads(result);assert z["status"]=="PARTIAL" and len(z["roles"])==4 and set(z["technical_alignment"]["phases"])=={"prepare","demucs"}
        try:handoff.make(d/"arm",raw,pin,row["raw"].encode(),row["sha256"],bind,bh,track,**dict(args,authorize=lambda *a:False))
        except ValueError as e:assert str(e)=="delivery current authority"
        else:raise AssertionError("authority accepted")
        print(json.dumps(dict(task="P03",alias=track,raw=result.decode(),sha256=hashlib.sha256(result).hexdigest(),binding=bind.decode()),allow_nan=False),flush=True)
    print("P03_CONSUMER_HANDOFF_2_OF_2",flush=True)
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:]))
