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
    import p04_consumer_handoff as handoff
    D=repo/"docs/architecture/v020/sap-v2"
    frag=[];ev={}
    for name,result in (("P03-MODULE-REGISTRY.json","P03-RETAINED-ADAPTATION-RESULT.json"),("P04-MODULE-REGISTRY-V4.json","P04-NATIVE-ASSET-DELTA-RESULT.json")):
        r=(D/name).read_bytes();frag.append((r,sha(D/name)));e=(D/result).read_bytes();ev[pcm.digest(e)]=e
    bind=bindings.bind(frag,[("CAP-P03-WAVEFORM@1","IMPL-P03-WAVEFORM@1"),("CAP-P04-ACOUSTIC-FRAMES@1","IMPL-P04-ACOUSTIC-FRAMES@1")],
         read_asset=lambda p:(repo/p).read_bytes(),read_evidence=ev.__getitem__,authorize=lambda r:json.loads(r)["scope"]=="ADAPTATION_EVALUATION_ONLY")
    bh=pcm.digest(bind)
    schema=json.loads((repo/"docs/architecture/v020/song-assets/records.schema.json").read_bytes())
    outroot=pathlib.Path(tempfile.mkdtemp(prefix="sap-v2-p04-consumer-",dir=w))
    for row in json.loads((D/"P04-NATIVE-ASSET-DELTA-RESULT.json").read_bytes())["rows"]:
        i=row["alias"];m=files[i-1];src=old/"sources"/m["file"];assert src.resolve().parent==(old/"sources").resolve() and sha(src)==m["sha256"] in allowed
        raw=(D/("P04-DELIVERY-%02d.json"%i)).read_bytes();pin=pcm.digest(raw)
        event=(D/("P04-EVENT-DELIVERY-%02d.json"%i)).read_bytes();eh=pcm.digest(event)
        path=w/row["local_locator"];assert path.resolve().is_relative_to(w.resolve()) and not path.is_symlink()
        npz=path.read_bytes();meta=path.with_name("acoustic-metadata.json").read_bytes();mh=row["metadata_sha256"]
        auth=lambda h,r:h==pin and r["source_sha256"]==m["sha256"]
        result,assets=handoff.make(raw,pin,meta,mh,npz,event,eh,bind,bh,schema,authorize=auth)
        z=json.loads(result);assert z["status"]=="PARTIAL" and len(z["artifacts"])==4
        root=outroot/("%02d"%i)
        for k,v in assets.items():
            dest=root/k;dest.parent.mkdir(parents=True,exist_ok=True,mode=0o700);dest.write_bytes(v)
        for a in z["artifacts"]:
            dest=root/a["path"];assert dest.stat().st_size==a["bytes"] and sha(dest)==a["sha256"]
        try:handoff.make(raw,pin,meta,mh,npz,event,eh,bind,bh,schema,authorize=lambda *a:False)
        except ValueError as e:assert str(e)=="delivery current authority"
        else:raise AssertionError("authority accepted")
        (root/"handoff.json").write_bytes(result)
        print(json.dumps(dict(task="P04",alias=i,raw=result.decode(),sha256=pcm.digest(result),binding=bind.decode(),local_locator=str(root.relative_to(w))),allow_nan=False),flush=True)
    print("P04_CONSUMER_HANDOFF_2_OF_2",flush=True)
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:]))
