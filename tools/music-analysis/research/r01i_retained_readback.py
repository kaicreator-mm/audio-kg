"""Local-only previous two-song receipt readback; never dispatch model."""
import hashlib,json,pathlib,sys,time
from retained_separation import verify,sha
PINS={"request":"095583b7db5bda63ef49a78548e578b8bfa4e176c4a0e1282a4c7314a7c937d6",
"child-result":"ef5256b26b30f006581ff47dd7ba7d50e53a48ab1d6449726e8e717b5ef7219d",
"child-timing":"252175c1e6d9a452a5fd206b2b96cdcc984602a3f0e0291fb14c63e6cdeec443",
"manager-end":"4dd15168252b38d1f017da58ed90f73d98d8d8151e8f0245869596ae891e7439"}
def main(w):
    old=w/"t05-execution-7408431366";d=w/"t05-redispatch-7413398464"
    assert sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895"
    assert sha(w/"t05-live-candidate-7f8ca05.private.json")=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5"
    a=json.loads((old/"authenticated-comment.json").read_bytes())
    assert a["id"]==7408431366 and a["login"]=="kaicreator-mm"
    assert hashlib.sha256(a["body"].encode()).hexdigest()=="67e7b59cd11f3bca2789cf276ef67095a30f1e19f777f672b96df04c01a244a0"
    assert "decision=ACCEPT_SCOPED_TWO_REAL_SONG_EXECUTION_ADMISSION" in a["body"]
    assert (d/"authority.txt").read_text().startswith("owner redispatch #236/7413398464")
    start=time.monotonic()
    def authorize(pins,req):
        return pins==PINS and set(req["inputs"])=={"admitted-01","admitted-02"} and req["runtime"]=="55203377d517f80915ed254d05c6deebb7669ccdf557d91b5d252d857c34af43"
    out=verify(d/"arm",PINS,authorize=authorize)
    out["readback_seconds"]=time.monotonic()-start
    print(json.dumps(out,allow_nan=False))
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
