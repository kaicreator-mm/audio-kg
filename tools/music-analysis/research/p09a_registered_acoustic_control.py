"""Actual public-source registered capability and budgeted subprocess control."""
import json,os,pathlib,sys,tempfile,wave
import numpy as np
import unified
import sap_v2_contract as c
import pipeline_v2_trial as t
import pipeline_v2_intent as p
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_invoke as v
from song_assets import pipeline_v2_registered_acoustic as a
P=pathlib.Path
SOURCE="ce2128d9bfcd434a9c1507d1f2fcd504677e0b1e0fb5fe8bbe07406158df144f"
D="docs/architecture/v020/sap-v2/"
def run(path,root):
    assert a.file_sha(path)==SOURCE
    store=root/"objects";store.mkdir()
    def put(raw):
        h=b.sha(raw);f=store/h
        if f.exists():assert f.read_bytes()==raw
        else:
            with f.open("xb") as w:w.write(raw);w.flush();os.fsync(w.fileno())
        return h
    def read(h):
        f=store/h
        return f.read_bytes() if f.is_file() else None
    reg=(a.ROOT/(D+"P04-MODULE-REGISTRY-V4.json")).read_bytes()
    ev=(a.ROOT/(D+"P04-NATIVE-ASSET-DELTA-RESULT.json")).read_bytes()
    assert a.blob(reg)=="8c599d8093d98f80506e4726f55314786525da6a"
    eh=put(ev);assert eh=="fe40b180ac136fc39f8492aa2f79d13c8afe61e1efa929833f3ac994aac759c3"
    gh=put(reg)
    for name in (a.ASSET,a.DEPENDENCY,a.WORKER):put((a.ROOT/name).read_bytes())
    lo,hi=44100,396900
    # Fixed actual source and interval, educational scoped fixture authority.
    rec,bind=a.recipe(path,SOURCE,lo,hi,reg,gh,read_blob=read,
        authorize_binding=lambda raw:json.loads(raw)["scope"]=="ADAPTATION_EVALUATION_ONLY",
        authorize_recipe=lambda raw:json.loads(raw)["source_sha256"]==SOURCE)
    rh,bh=put(rec),put(bind);r=json.loads(rec)
    source=p.source_identity(path,SOURCE,"vocadito-30-public-reference",{})
    authority=put(c.canonical(dict(scope="PUBLIC_REFERENCE_ADAPTATION_FIXTURE_ONLY",source_sha256=SOURCE,recipe_sha256=rh)))
    cost=dict(wall_seconds=10,host_bytes=512*1024**2,gpu_bytes=0,output_bytes=4096,provider_calls=0)
    card=put(c.canonical(dict(format="audio-kg-trial-card/1",task="R02A",stage="mix_cpu",recipe_sha256=rh,
        source_sha256=SOURCE,budget=cost,metrics=["eight native RMS peak observations"],decision_rule="independent numeric parity; no production")))
    child=t.freeze(path,source,"mix_cpu",rh,card,authority,cost,read_blob=read,admit=lambda _:True)
    ch=b.sha(child)
    arm=c.canonical(dict(format=b.FORMAT,kind="QUALIFICATION_ARM",source=source,arm_ref="registered-acoustic-fixture",
                      authority_sha256=authority,children=[ch],budget=cost));anchor=b.sha(arm)
    env=dict(PYTHONPATH=os.environ["PYTHONPATH"],CUDA_VISIBLE_DEVICES="",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",
             MKL_NUM_THREADS="1",NUMBA_NUM_THREADS="1",PATH="/usr/bin:/bin",LANG="C.UTF-8")
    observations=[];terminals=set()
    kw=dict(read_blob=read,admit_arm=lambda x:x==arm,admit_child=lambda x:x==child,admit_attempt=lambda x:json.loads(x)["child_sha256"]==ch,
        verify_recipe=lambda x:x==rec,verify_inputs=lambda x:json.loads(x)["source"]==source and json.loads(x)["recipe_sha256"]==rh and json.loads(x)["scope"]==r["interval"],
        publish_evidence=put,verify_terminal=lambda x:terminals.add(x) is None,env=env,observe=observations.append)
    def call(db,**over):
        return a.invoke(db,arm,anchor,child,ch,path,rec,bind,None,**dict(kw,**over))
    db=unified.open_db(root/"unified.sqlite");b.initialize(db);b.open_arm(db,arm,anchor,path,read_blob=read,admit_arm=lambda x:x==arm)
    negatives=[]
    def reject(fn,word):
        try:fn()
        except ValueError as e:
            assert word in str(e),(word,str(e));negatives.append(str(e))
        else:raise AssertionError(word)
    try:
        # Negative authorization or evidence drift before actual reservation.
        reject(lambda:call(db,verify_recipe=lambda _:False),"registered recipe authority")
        reject(lambda:call(db,read_blob=lambda h:read(h)+b"x" if h==eh else read(h)),"actual evaluation evidence")
        reject(lambda:call(db,verify_inputs=lambda _:False),"trial input authority")
        assert not observations and db.execute("SELECT count(*) FROM sap_v2_trial_reservation").fetchone()[0]==0
        payload,terminal,ran=call(db)
        assert ran and len(observations)==1 and len(payload["rows"])==8
        with wave.open(str(path),"rb") as w:
            w.setpos(lo);x=np.frombuffer(w.readframes(hi-lo),dtype="<i2").astype(np.float64).reshape(8,44100,w.getnchannels())/32768
        expected_rms=np.sqrt(np.mean(x*x,axis=(1,2))).astype("<f4")
        expected_peak=np.max(np.abs(x),axis=(1,2)).astype("<f4")
        assert np.array_equal(np.array([v["rms"] for v in payload["rows"]],dtype="<f4"),expected_rms)
        assert np.array_equal(np.array([v["peak"] for v in payload["rows"]],dtype="<f4"),expected_peak)
        assert all(v["above_full_scale"]==0 for v in payload["rows"])
        term=json.loads(terminal);assert term["state"]=="DONE" and term["observed"]["host_bytes"]==observations[0]["wait4_peak_rss_bytes"]
        ev_bytes=read(term["evidence_sha256"]);assert b.sha(ev_bytes)==term["evidence_sha256"]
        assert call(db)==(payload,terminal,False) and len(observations)==1
    finally:db.close()
    db=unified.open_db(root/"unified.sqlite")
    try:
        assert call(db,verify_terminal=lambda x:x==terminal)==(payload,terminal,False)
        assert len(observations)==1 and db.execute("SELECT count(*) FROM stage WHERE name=?",(v.NAME,)).fetchone()[0]==1
        assert db.execute("SELECT count(*) FROM sap_v2_trial_reservation").fetchone()[0]==1
        assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        reject(lambda:call(db,verify_terminal=lambda _:False),"trial not reusable")
        reject(lambda:call(db,read_blob=lambda h:read(h)+b"x" if h==term["evidence_sha256"] else read(h)),"registered terminal evidence pin")
        assert len(observations)==1
        z=dict(source_sha256=SOURCE,scope=r["interval"],recipe_sha256=rh,binding_sha256=bh,registry_sha256=gh,evaluation_sha256=eh,
            source_pins=r["source_pins"],runtime=r["runtime"],observed=observations[0],terminal=term,terminal_sha256=b.sha(terminal),
            output_rows=len(payload["rows"]),independent_rms_peak_parity=True,exact_cache_reuse=True,reopen_reuse=True,actual_process_calls=1,
            reservations=1,stage_rows=1,negative_tests=negatives,acceptedClaims=0)
        print("P09A_REGISTERED_ACOUSTIC_CONTROL",json.dumps(z,sort_keys=True,allow_nan=False),flush=True)
    finally:db.close()
if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="p09a-registered-acoustic-") as d:run(P(sys.argv[1]),P(d))
