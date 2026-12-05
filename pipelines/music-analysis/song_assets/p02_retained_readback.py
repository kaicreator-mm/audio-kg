"""Owner-directed P02 local-only readback of retained, previously admitted songs.

No source acquisition, GPU, provider transfer, new semantic request, or
production intent. Outputs only counts/geometry/digests, no audio.
"""
import hashlib,json,pathlib,tempfile,time,sys
import numpy as np
import pipeline_v2_intent as p
import pipeline_v2_prepare as prep
import pipeline_v2_pcm as pcm

def file_sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""):h.update(b)
    return h.hexdigest()

def main(w):
    old=w/"t05-execution-7408431366"; d=w/"t05-redispatch-7413398464"
    receipt=old/"admission.json"; candidate=w/"t05-live-candidate-7f8ca05.private.json"
    assert file_sha(receipt)=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895"
    assert file_sha(candidate)=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5"
    auth=json.loads((old/"authenticated-comment.json").read_bytes())
    assert auth["id"]==7408431366 and auth["login"]=="kaicreator-mm"
    assert hashlib.sha256(auth["body"].encode()).hexdigest()=="67e7b59cd11f3bca2789cf276ef67095a30f1e19f777f672b96df04c01a244a0"
    assert "decision=ACCEPT_SCOPED_TWO_REAL_SONG_EXECUTION_ADMISSION" in auth["body"]
    assert (d/"authority.txt").read_text().startswith("owner redispatch #236/7413398464")
    allowed={s["sha256"] for s in json.loads(candidate.read_bytes())["sources"]}
    files=json.loads((old/"sources/manifest.json").read_bytes())["files"]
    assert len(files)==len(allowed)==2 and {m["sha256"] for m in files}==allowed
    # Actual previous local execution material only; no external rights inferred.
    for i,m in enumerate(files,1):
        start=time.monotonic()
        src=old/"sources"/m["file"];assert src.resolve().parent==(old/"sources").resolve()
        h=m["sha256"];assert file_sha(src)==h
        source=p.source_identity(src,h,m["id"],{})
        def local_auth(s):return s==source and s["content_sha256"] in allowed
        with tempfile.TemporaryDirectory(prefix="p02-real-readback-") as tmp:
            raw,x=prep.prepare(src,source,duration="long-360",authorize=local_auth)
            a=pcm.digest(raw);obj=prep.verify_pcm(raw,x,a,source);clock=obj["clock"]
            rec=pcm.persist(tmp,raw,x,a,source)
            y=pcm.restore(tmp,rec,pcm.digest(rec),raw,a,source,src,authorize=local_auth)
            assert np.array_equal(x,y)
            rr,z=pcm.resample(tmp,raw,x,a,source,16000,authorize=local_auth)
            n=clock["frame_count"];mid=n//2
            left,l=pcm.region(tmp,rr,pcm.digest(rr),raw,a,source,src,0,mid,authorize=local_auth)
            right,r=pcm.region(tmp,rr,pcm.digest(rr),raw,a,source,src,mid,n,authorize=local_auth)
            assert l["target_end_frame"]==r["target_start_frame"]
            assert np.array_equal(left,z[:len(left)]) and np.array_equal(right,z[len(left):])
            assert len(left)+len(right)==len(z)
            print(json.dumps(dict(alias="retained-"+str(i),source_sha256=h,clock=clock,
                native_pcm_sha256=obj["native"]["decoded_pcm_sha256"],native_bytes=x.nbytes,
                resampled_rate=16000,resampled_frames=len(z),resampled_bytes=z.nbytes,
                shared_readback_equal=True,contiguous=True,wall_seconds=time.monotonic()-start)),flush=True)
    print("P02_RETAINED_TWO_LOCAL_READBACK_PASS",flush=True)
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
