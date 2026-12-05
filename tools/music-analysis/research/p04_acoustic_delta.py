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
    import pipeline_v2_acoustic_asset as acoustic
    outroot=pathlib.Path(tempfile.mkdtemp(prefix="sap-v2-acoustic-",dir=w))
    for i,m in enumerate(files,1):
        t=time.monotonic()
        path=old/"sources"/m["file"];assert path.resolve().parent==(old/"sources").resolve()
        source=p.source_identity(path,m["sha256"],m["id"],{})
        auth=lambda s:s==source and s["content_sha256"] in allowed
        bundle=(repo/"docs/architecture/v020/sap-v2"/("P04-DELIVERY-%02d.json"%i)).read_bytes()
        bh=pcm.digest(bundle)
        authority=lambda pin,r:pin==bh and r["source_sha256"]==source["content_sha256"] and auth(source)
        prepared,x=prep.prepare(path,source,duration="long-360",authorize=auth)
        raw,meta=acoustic.make(bundle,bh,prepared,pcm.digest(prepared),x,source,authorize=authority)
        target=outroot/("%02d"%i)/"features";target.mkdir(parents=True,mode=0o700)
        (target/"acoustic.npz").write_bytes(raw);(target/"acoustic-metadata.json").write_bytes(meta)
        verified=acoustic.check((target/"acoustic.npz").read_bytes(),(target/"acoustic-metadata.json").read_bytes(),pcm.digest(meta),bundle,bh,authorize=authority)
        try:acoustic.check(raw[:-1]+bytes([raw[-1]^1]),meta,pcm.digest(meta),bundle,bh,authorize=authority)
        except ValueError as e:assert str(e)=="acoustic artifact binding"
        else:raise AssertionError("tampered NPZ accepted")
        try:acoustic.check(raw,meta,pcm.digest(meta),bundle,bh,authorize=lambda *a:False)
        except ValueError as e:assert str(e)=="delivery current authority"
        else:raise AssertionError("denied NPZ accepted")
        print(json.dumps(dict(alias=i,metadata=verified,metadata_sha256=pcm.digest(meta),local_locator=str((target/"acoustic.npz").relative_to(w)),wall_seconds=time.monotonic()-t)),flush=True)
    print("P04_ACOUSTIC_NPZ_2_OF_2",flush=True)
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:]))
