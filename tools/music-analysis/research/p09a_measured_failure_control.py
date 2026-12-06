"""Actual measured timeout, immutable terminal and readback after DB reopen."""
import json,os,pathlib,sys,tempfile
import unified
import sap_v2_contract as c
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_failure as f
import pipeline_v2_trial_invoke as v
from song_assets.pipeline_v2_local_process import Limits,run_json
from p09a_process_crash_control import fixture

def run(root):
    db,raw,anchor,path,children,put,blobs,invoke=fixture(root)
    evidence_dir=root/"evidence";evidence_dir.mkdir()
    observations=[]
    def publish(raw):
        h=b.sha(raw);p=evidence_dir/h
        if p.exists():assert p.read_bytes()==raw
        else:
            with p.open("xb") as file:file.write(raw);file.flush();os.fsync(file.fileno())
        blobs[h]=raw
        return h
    def read(h):
        p=evidence_dir/h
        return p.read_bytes() if p.is_file() else blobs.get(h)
    env=dict(os.environ,CUDA_VISIBLE_DEVICES="",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
    def timeout():
        out=run_json([sys.executable,"-c","import time;time.sleep(10)"],cwd=root,env=env,
                     limits=Limits(1,128*1024**2,1024,4096))
        observations.append(out)
        assert out["status"]=="TIMEOUT"
        raise f.ProcessFailure(out)
    def rejected(fn,phrase):
        try:fn()
        except ValueError as e:
            assert phrase in str(e),(phrase,str(e));return str(e)
        raise AssertionError("expected rejection "+phrase)
    negatives=[]
    try:
        rejected(lambda:invoke(children[0],None,run=timeout,publish_evidence=publish,read_blob=read),"bounded worker TIMEOUT")
        identity,head,state,terminal=db.execute("SELECT identity,receipt,state,terminal FROM sap_v2_trial_reservation WHERE arm=?",(anchor,)).fetchone()
        term=json.loads(terminal);pin=b.sha(terminal)
        assert state=="FAILED" and term["observed"]==f.observation(observations[0]) and term["observed"]["wall_seconds"]>=1
        assert db.execute("SELECT count(*) FROM stage WHERE name=?",(v.NAME,)).fetchone()[0]==0
        auth=lambda x:x==terminal
        tr,ev=f.read_failed(db,anchor,identity,head,pin,read_blob=read,verify_terminal=auth)
        assert tr==term and ev["process"]==observations[0]
        # Exact FAILED terminal is immutable; an altered retry is not reusable.
        negatives.append(rejected(lambda:invoke(children[0],None,run=timeout,publish_evidence=publish,read_blob=read),"trial not reusable"))
        assert len(observations)==1
        # Unknown controller failure remains distinct, with no invented costs.
        negatives.append(rejected(lambda:invoke(children[1],head,run=lambda:(_ for _ in ()).throw(ValueError("unknown worker")),publish_evidence=publish,read_blob=read),"unknown worker"))
        rows=db.execute("SELECT identity,receipt,state,terminal FROM sap_v2_trial_reservation WHERE arm=? ORDER BY sequence",(anchor,)).fetchall()
        unknown=json.loads(rows[1][3]);assert unknown["state"]=="FAILED" and unknown["observed"] is None
        negatives.append(rejected(lambda:invoke(children[2],rows[1][1],run=timeout,publish_evidence=publish,read_blob=read),"arm aggregate budget"))
        assert len(observations)==1 and len(rows)==2
    finally:db.close()
    # Reopen actual on-disk ledger and evidence; no in-memory publication used.
    db=unified.open_db(root/"unified.sqlite")
    try:
        disk=lambda h:(evidence_dir/h).read_bytes()
        after=f.read_failed(db,anchor,identity,head,pin,read_blob=disk,verify_terminal=auth)
        assert after==(tr,ev)
        negatives.append(rejected(lambda:f.read_failed(db,anchor,identity,head,pin,read_blob=lambda h:disk(h)+b"x",verify_terminal=auth),"failure evidence pin"))
        negatives.append(rejected(lambda:f.read_failed(db,anchor,identity,head,pin,read_blob=disk,verify_terminal=lambda _:False),"failure terminal authority"))
        negatives.append(rejected(lambda:f.read_failed(db,anchor,rows[1][0],head,pin,read_blob=disk,verify_terminal=auth),"failure terminal anchor"))
        negatives.append(rejected(lambda:f.read_failed(db,anchor,identity,head,"0"*64,read_blob=disk,verify_terminal=auth),"failure terminal anchor"))
        assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        result=dict(actual_process_calls=len(observations),actual_observation=observations[0],measured_terminal=term,terminal_sha256=pin,
                    evidence=ev,unknown_failure_terminal=unknown,reopened_readback=True,stage_rows=0,reservations=2,negative_tests=negatives,
                    scope="synthetic fixture authority, measured trusted local process timeout and separate unknown failure, no production or group resource qualification",acceptedClaims=0)
        print("P09A_MEASURED_FAILURE_CONTROL",json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
    finally:db.close()
if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="p09a-measured-failure-") as d:run(pathlib.Path(d))
