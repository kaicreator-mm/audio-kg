"""Explicit reconciliation of known first aggregate control failure.
No retry, no refund; current controller and exact observed retired unit
are required. Unknown whole-attempt cost remains null.
"""
import json,pathlib,sys,os
import sap
import sap_v2_contract as c
import pipeline_v2_trial_budget as b
import pipeline_v2_intent as intent
import unified
P=pathlib.Path
ARM="7a102394aaeee91bdef1588b7fc3c6dc2f1020b48530463ab8485ba340a69560"
RES="1abbf48d35c1cfef4a7d5633b098a88216c2db0f06e2bbd7f764554a9bc819de"
SOURCE="8db8c65d6ab0da941ee0072e2a9d0599c3a1bb88464cc239d207475e0cc129e7"
INVOCATION="122e817246324c0db52e9a22ffc36c31"
def run(w):
    root=w/"p09-aggregate-255-6eb1ee80";work=root/"phase-demucs"
    c.need(not root.is_symlink() and root.stat().st_mode&0o077==0,"P09 exact private failed run")
    old=w/"t05-execution-7408431366";mf=w/"t05-live-candidate-7f8ca05.private.json"
    c.need(c.file_sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895" and c.file_sha(mf)=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5","P09 current source authority")
    f=next(x for x in sap.read_json(old/"sources/manifest.json")["files"] if x["sha256"]==SOURCE)
    path=sap.safe(old/"sources",f["file"]);source=intent.source_identity(path,SOURCE,f["id"],{})
    def read(h):
        v=sap.safe(root,"objects/"+h).read_bytes();c.need(b.sha(v)==h,"P09 retained object pin");return v
    def put(raw):
        h=b.sha(raw);p=root/"objects"/h
        if p.exists():c.need(read(h)==raw,"P09 existing evidence")
        else:
            with p.open("xb") as o:o.write(raw);o.flush();os.fsync(o.fileno())
        return h
    db=unified.open_db(root/"unified.sqlite")
    try:
        raw,head=db.execute("SELECT body,head FROM sap_v2_trial_arm WHERE anchor=?",(ARM,)).fetchone()
        c.need(b.sha(raw)==ARM and head==RES and json.loads(raw)["source"]==source,"P09 exact failed arm")
        identity,res,state,oldterm=db.execute("SELECT identity,body,state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND receipt=?",(ARM,RES)).fetchone()
        c.need(b.sha(res)==RES and state in ("RESERVED","FAILED") and json.loads(res)["stage"]=="demucs","P09 exact failed reservation")
        paths=("request.json","cgroup-observed.json","manager-end.json","manager-retired.json","resource-samples.jsonl","child-stderr.txt")
        data={n:sap.safe(work,n).read_bytes() for n in paths}
        cg=json.loads(data["cgroup-observed.json"]);end=json.loads(data["manager-end.json"]);ret=json.loads(data["manager-retired.json"])
        req=json.loads(data["request.json"]);samples=[json.loads(x) for x in data["resource-samples.jsonl"].splitlines()]
        c.need(cg["invocation_id"]==end["InvocationID"]==INVOCATION and cg["child_returncode"]==1 and end["ExecMainStatus"]=="1" and end["ActiveState"]=="failed" and end["MainPID"]=="0" and ret["ActiveState"]=="inactive" and ret["MainPID"]=="0" and b"ValueError: native output naming" in data["child-stderr.txt"] and not (work/"child-result.json").exists(),"P09 authenticated failed child terminal")
        c.need(req["inputs"][f["id"]]["separation_input"]["path"]=="demucs-input.wav" and req["inputs"][f["id"]]["separation_input"]["sha256"]==c.file_sha(root/"demucs-input.wav"),"P09 failed input pin")
        device=[v for v in samples if "gpu_memory_used_mib" in v and "gpu_util_pct" in v]
        c.need(device and all(v["gpu_memory_used_mib"]==0 and v["gpu_util_pct"]==0 for v in device),"P09 failed sampled GPU")
        evidence=dict(format="audio-kg-p09-reconciled-supervised-failure/1",arm_sha256=ARM,reservation_sha256=RES,identity=identity,source_sha256=SOURCE,
            source_job="job_01M979X6TQ0048X93RXREMGCFD",invocation_id=INVOCATION,exit_code=1,cause="NATIVE_OUTPUT_NAMING",child_wall_ns=cg["child_wall_ns"],
            cgroup_memory_peak=cg["memory_peak"],sampled_gpu_peak_mib=0,gpu_samples=len(device),resource_samples=len(samples),input_wav_bytes=(root/"demucs-input.wav").stat().st_size,
            receipt_pins={k:put(v) for k,v in data.items()},observed=None,observed_scope="CHILD_ONLY; WHOLE_ATTEMPT_COST_UNKNOWN",acceptedClaims=0)
        eh=put(c.canonical(evidence));term=b.finish(db,raw,ARM,path,identity,RES,"FAILED",None,eh,read_blob=read,admit_arm=lambda x:x==raw,verify_terminal=lambda x:json.loads(x)["evidence_sha256"]==eh)
        c.need(json.loads(term)["state"]=="FAILED" and (oldterm is None or oldterm==term),"P09 failure terminal")
        c.need(db.execute("SELECT state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND receipt=?",(ARM,RES)).fetchone()==("FAILED",term),"P09 failed terminal readback")
        c.need(db.execute("SELECT count(*) FROM sap_v2_trial_reservation WHERE arm=?",(ARM,)).fetchone()[0]==3,"P09 no new reservation")
        print("P09_GPU_FAILURE_RECONCILED",json.dumps(dict(evidence,terminal_sha256=put(term),evidence_sha256=eh,states=["DONE","DONE","FAILED"],new_dispatches=0),sort_keys=True),flush=True)
    finally:db.close()
if __name__=="__main__":run(P(sys.argv[1]))
