"""Measured local-worker failure evidence, scoped to a reserved attempt.

Not a source authorization or aggregate resource monitor. Existing terminal
format and ledger are reused. Unknown failures keep their historical path.
"""
import json
import math
import sap_v2_contract as c
import pipeline_v2_trial_budget as b

FIELDS={"status","exit_code","payload","wall_seconds","wall_seconds_ceiling",
        "wait4_peak_rss_bytes","stdout_bytes_observed","stderr_bytes_observed",
        "stream_cap","address_space_limit","per_file_limit"}

def observation(outcome):
    c.need(isinstance(outcome,dict) and set(outcome) in (FIELDS,FIELDS|{"retained_new_pcm_bytes"}),"failure process fields")
    status=outcome["status"];code=outcome["exit_code"];elapsed=outcome["wall_seconds"]
    c.need(status in ("TIMEOUT","STREAM_LIMIT","NONZERO_EXIT","INVALID_OUTPUT") and
           outcome["payload"] is None and type(code) is int,"failure process state")
    c.need((status!="NONZERO_EXIT" or code!=0) and (status!="INVALID_OUTPUT" or code==0),"failure exit state")
    c.need(type(elapsed) in (int,float) and math.isfinite(elapsed) and elapsed>=0 and
           type(outcome["wall_seconds_ceiling"]) is int and outcome["wall_seconds_ceiling"]==math.ceil(elapsed),
           "failure elapsed")
    for k in FIELDS-{"status","exit_code","payload","wall_seconds","wall_seconds_ceiling"}:
        c.need(type(outcome[k]) is int and outcome[k]>=0,"failure resource fields")
    n=outcome["stdout_bytes_observed"]+outcome["stderr_bytes_observed"]
    cap=outcome["stream_cap"]
    c.need(cap>0 and n<=cap+1 and (n>cap)==(status=="STREAM_LIMIT"),"failure stream accounting")
    c.need(outcome["address_space_limit"]>0 and outcome["per_file_limit"]>0,"failure limit fields")
    # P09 optionally observes retained attempt-local PCM/scratch bytes even
    # when no canonical payload was committed. Legacy receipts remain exact.
    retained=outcome.get("retained_new_pcm_bytes",0)
    c.need(type(retained) is int and retained>=0,"failure retained bytes")
    return dict(wall_seconds=outcome["wall_seconds_ceiling"],host_bytes=outcome["wait4_peak_rss_bytes"],
                gpu_bytes=0,output_bytes=retained,provider_calls=0)

class ProcessFailure(ValueError):
    def __init__(self,outcome):
        observation(outcome)
        self.outcome=json.loads(c.canonical(outcome))
        super().__init__("bounded worker "+outcome["status"])

def evidence(reservation,outcome):
    r=json.loads(reservation);cost=observation(outcome)
    return c.canonical(dict(format="audio-kg-local-failure-evidence/"+("2" if "retained_new_pcm_bytes" in outcome else "1"),identity=r["identity_sha256"],
        arm_sha256=r["arm_sha256"],child_sha256=r["child_sha256"],recipe_sha256=r["recipe_sha256"],
        reservation_sha256=b.sha(reservation),status="FAILED",observed=cost,process=outcome,
        resource_scope="DIRECT_CHILD_WAIT4_AND_RETAINED_PCM_SCRATCH_NO_PUBLISHED_PAYLOAD" if "retained_new_pcm_bytes" in outcome else "DIRECT_CHILD_WAIT4_AND_NO_PUBLISHED_PAYLOAD"))

def read_failed(db,anchor,identity,reservation_sha,terminal_sha,*,read_blob,verify_terminal):
    """Read only an externally anchored measured failure, not an authority grant."""
    c.need(all(c.pin(x) for x in (anchor,identity,reservation_sha,terminal_sha)),"failure read anchors")
    row=db.execute("SELECT receipt,body,state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",
                   (anchor,identity)).fetchone()
    c.need(row is not None and row[0]==reservation_sha and b.sha(row[1])==reservation_sha and
           row[2] in ("FAILED","OVERRUN") and isinstance(row[3],bytes) and b.sha(row[3])==terminal_sha,
           "failure terminal anchor")
    r=json.loads(row[1]);term=json.loads(row[3])
    c.need(r["arm_sha256"]==anchor and r["identity_sha256"]==identity and term["reservation_sha256"]==reservation_sha and
           term["requested_state"]=="FAILED" and term["state"]==row[2] and
           callable(verify_terminal) and verify_terminal(row[3]) is True,"failure terminal authority")
    raw=read_blob(term["evidence_sha256"])
    c.need(isinstance(raw,bytes) and b.sha(raw)==term["evidence_sha256"],"failure evidence pin")
    ev=json.loads(raw);expected=evidence(row[1],ev["process"])
    c.need(raw==expected and term["observed"]==ev["observed"],"failure evidence binding")
    over=any(term["observed"][k]>r["reserved"][k] for k in b.KEYS)
    c.need(term["state"]==("OVERRUN" if over else "FAILED"),"failure terminal accounting")
    return term,ev
