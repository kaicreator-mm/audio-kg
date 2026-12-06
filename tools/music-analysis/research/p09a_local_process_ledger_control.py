"""Actual bounded process adapter composed with existing P09A SQLite seam.
Fixture-only authority, no production, GPU or external provider.
"""
import json,os,pathlib,sys,tempfile
import sap_v2_contract as c
import pipeline_v2_trial_invoke as v
from song_assets.pipeline_v2_local_process import Limits,run_json
from p09a_process_crash_control import fixture

def run(root):
    db,raw,anchor,path,children,put,blobs,invoke=fixture(root)
    outcomes=[]
    env=dict(os.environ,CUDA_VISIBLE_DEVICES="",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
    def execute(code,wall):
        o=run_json([sys.executable,"-c",code,str(path)],cwd=root,env=env,
                   limits=Limits(wall,512*1024**2,1024,4096))
        outcomes.append(o)
        if o["status"]!="DONE":raise ValueError("bounded worker "+o["status"])
        return o["payload"]
    def measure(payload):
        o=outcomes[-1];assert o["status"]=="DONE" and payload==o["payload"]
        return dict(wall_seconds=o["wall_seconds_ceiling"],host_bytes=o["wait4_peak_rss_bytes"],
                    gpu_bytes=0,output_bytes=len(c.canonical(payload)),provider_calls=0)
    code="import numpy as np,sys,json; x=np.fromfile(sys.argv[1],dtype='<f4'); print(json.dumps({'peak_hz':int(np.argmax(np.abs(np.fft.rfft(x))))}))"
    try:
        payload,term,ran=invoke(children[0],None,run=lambda:execute(code,2),measure=measure)
        assert ran and payload=={"peak_hz":440}
        done=json.loads(term);head=done["reservation_sha256"]
        assert done["state"]=="DONE" and done["observed"]["host_bytes"]==outcomes[0]["wait4_peak_rss_bytes"]
        reuse=invoke(children[0],None,run=lambda:execute(code,2),measure=measure)
        assert reuse==(payload,term,False) and len(outcomes)==1
        try:invoke(children[1],head,run=lambda:execute("import time;time.sleep(10)",1),measure=measure)
        except ValueError as e:assert str(e)=="bounded worker TIMEOUT"
        else:raise AssertionError("timeout not rejected")
        rows=db.execute("SELECT receipt,state,terminal FROM sap_v2_trial_reservation WHERE arm=? ORDER BY sequence",(anchor,)).fetchall()
        assert len(rows)==2 and [x[1] for x in rows]==["DONE","FAILED"]
        fail=json.loads(rows[1][2]);assert fail["observed"] is None
        assert db.execute("SELECT count(*) FROM stage WHERE name=?",(v.NAME,)).fetchone()[0]==1
        try:invoke(children[2],rows[1][0],run=lambda:execute(code,2),measure=measure)
        except ValueError as e:assert "arm aggregate budget" in str(e)
        else:raise AssertionError("budget bypass")
        assert len(outcomes)==2
        assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        result=dict(actual_invocations=len(outcomes),stage_rows=1,reservations=2,done_terminal=done,failed_terminal=fail,
            process_observations=outcomes,exact_reuse=True,timeout_rejected=True,third_rejected=True,
            note="Existing FAILED terminal observed=null; actual process observations separate; no automatic authority, production or full aggregate resource cap.",acceptedClaims=0)
        print("P09A_BOUNDED_LEDGER_CONTROL",json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
    finally:db.close()
if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="p09a-bounded-ledger-") as d:run(pathlib.Path(d))
