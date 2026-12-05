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
    import pipeline_v2_alignment as alignment
    req=json.loads((d/"arm/phase-prepare/request.json").read_bytes())
    for track,row in sorted(req["inputs"].items()):
        t=time.monotonic()
        m=next(f for f in files if f["sha256"]==row["source"]["sha256"])
        path=old/"sources"/m["file"];assert path.resolve().parent==(old/"sources").resolve()
        bundle=(repo/"docs/architecture/v020/sap-v2"/("P03-DELIVERY-"+track[-2:]+".json")).read_bytes()
        h=hashlib.sha256(bundle).hexdigest()
        auth=lambda pin,r:pin==h and r["source_sha256"]==m["sha256"] and m["sha256"] in allowed
        raw=alignment.observe(d/"arm",path,bundle,h,track,authorize=auth,
            authorize_receipts=lambda pins,req:pins==PINS and set(req["inputs"])=={"admitted-01","admitted-02"})
        z=json.loads(raw);assert z["diagnostic"]["qualification"]=="UNQUALIFIED"
        print(json.dumps(dict(alias=track,raw=raw.decode(),sha256=hashlib.sha256(raw).hexdigest(),wall_seconds=time.monotonic()-t)),flush=True)
    print("P03_ALIGNMENT_2_OF_2",flush=True)
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:]))
