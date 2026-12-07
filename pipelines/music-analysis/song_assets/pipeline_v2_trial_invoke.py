"""P09A local qualification invocation seam, not production dispatch.

The owning adapter supplies actual qualified inputs, resource enforcement and
measurement. This seam uses existing unified stage storage and conservative
arm reservation; a crash between stage commit and terminal commit stays
RESERVED and requires explicit reconciliation, never automatic redispatch.
"""
import json
import hashlib
import sap_v2_contract as c
import pipeline_v2_trial as t
import pipeline_v2_trial_budget as b
from knowledge_consumption import integrity

NAME="sap_v2:qualification"
def inputs(raw,anchor,child,child_sha,path,scope,implementation_sha,evidence,prerequisites,
           *,read_blob,admit_arm,admit_child):
    arm=b._arm(raw,anchor,path,read_blob,admit_arm)
    ch=t.authorize(child,child_sha,path,read_blob=read_blob,admit=admit_child)
    c.need(child_sha in arm["children"] and ch["source"]==arm["source"] and ch["stage"]!="semantic"
           and ch["budget"]["gpu_bytes"]==0,"local trial only")
    c.need(isinstance(scope,dict) and set(scope)=={"track","clock","start_frame","end_frame"},"trial scope")
    c.clock_check(scope["clock"]);c.need(scope["track"] in ("mix","vocals","bass","drums","other"),"trial track")
    c.need(scope["end_frame"] is not None,"trial interval")
    c.bounds(scope["start_frame"],scope["end_frame"],scope["clock"])
    c.need(isinstance(evidence,list) and 1<=len(evidence)<=16 and len(set(evidence))==len(evidence),"trial evidence")
    c.need(isinstance(prerequisites,dict) and len(prerequisites)<=6,"trial prerequisites")
    for pin in [implementation_sha,*evidence,*prerequisites.values()]:
        blob=read_blob(pin)
        c.need(c.pin(pin) and isinstance(blob,bytes) and hashlib.sha256(blob).hexdigest()==pin,"trial input evidence pin")
    return dict(format="audio-kg-qualification-stage-input/1",arm_sha256=anchor,child_sha256=child_sha,
                source=ch["source"],stage=ch["stage"],recipe_sha256=ch["recipe_sha256"],
                implementation_sha256=implementation_sha,scope=scope,evidence_sha256=evidence,
                prerequisites=prerequisites)

def invoke(db,raw,anchor,child,child_sha,path,scope,implementation_sha,evidence,prerequisites,
           expected_head,*,read_blob,admit_arm,admit_child,admit_attempt,verify_inputs,
           run,validate,measure,publish_evidence,verify_terminal,durable_checkpoint=False):
    """Execute one newly reserved local attempt or read its exact DONE result.

    run/measure must be bounded by the owning adapter; measure reports actual
    observed cost. The adapter publishes evidence bytes and returns their pin.
    No automatic retries, no claim that measured wall time enforces a deadline.
    """
    import unified
    args=dict(read_blob=read_blob,admit_arm=admit_arm,admit_child=admit_child)
    inp=inputs(raw,anchor,child,child_sha,path,scope,implementation_sha,evidence,prerequisites,**args)
    c.need(callable(verify_inputs) and verify_inputs(c.canonical(inp)) is True,"trial input authority")
    identity=unified.identity(NAME,inp);c.need(c.pin(identity),"trial stage identity")
    if durable_checkpoint:
        import p09_trial_recovery as recovery
        recovery.initialize(db)
    res,new=b.reserve(db,raw,anchor,path,child,child_sha,identity,expected_head,
                      **args,admit_attempt=admit_attempt)
    source=inp["source"];h=source["content_sha256"]
    def read():
        payload,actual=integrity.read(db,h,NAME,identity,unified.identity)
        c.need(actual==inp,"trial stage input drift")
        integrity.check_history(db,h,NAME,identity,payload,unified.identity)
        c.need(validate(payload) is True,"trial output fitness")
        return payload
    if not new:
        state,terminal=db.execute("SELECT state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",
                                  (anchor,identity)).fetchone()
        c.need(state=="DONE" and terminal is not None and verify_terminal(terminal) is True,"trial not reusable")
        term=json.loads(terminal)
        c.need(term["reservation_sha256"]==b.sha(res) and term["state"]=="DONE","trial terminal drift")
        return read(),terminal,False
    def check(payload):c.need(validate(payload) is True,"trial output fitness")
    try:
        # Existing cache payload without current terminal is not authority for
        # a new spend; do not silently recover a prior interrupted invocation.
        c.need(db.execute("SELECT 1 FROM stage WHERE content_sha=? AND name=? AND identity=?",
                          (h,NAME,identity)).fetchone() is None,"unreconciled trial payload")
        checkpoint=None
        def measured_run():
            nonlocal checkpoint
            out=run();check(out)
            checkpoint=recovery.save(db,anchor,identity,res,inp,out,measure(out),publish_evidence=publish_evidence,read_blob=read_blob)
            return out
        payload,_=unified.stage(db,source["source_ref"],h,NAME,inp,measured_run if durable_checkpoint else run,validator=check)
        payload=read()
        if durable_checkpoint:
            q=json.loads(checkpoint);observed=q["observed"];ev=q["evidence_sha256"]
            c.need(q["payload_sha256"]==integrity.digest(payload),"checkpoint committed payload")
        else:
            observed=measure(payload)
            ev=publish_evidence(c.canonical(dict(identity=identity,payload_sha256=integrity.digest(payload),observed=observed)))
        terminal=b.finish(db,raw,anchor,path,identity,b.sha(res),"DONE",observed,ev,
                   read_blob=read_blob,admit_arm=admit_arm,verify_terminal=verify_terminal)
        c.need(json.loads(terminal)["state"]=="DONE","trial overrun")
        return payload,terminal,True
    except Exception as error:
        state=db.execute("SELECT state FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",
                         (anchor,identity)).fetchone()
        if state and state[0]=="RESERVED":
            # Only a typed outcome from the owning bounded adapter supplies
            # measured failure cost. Other failures remain unknown.
            import pipeline_v2_trial_failure as failure
            observed=None
            if isinstance(error,failure.ProcessFailure):
                evidence_bytes=failure.evidence(res,error.outcome)
                observed=failure.observation(error.outcome)
            else:
                evidence_bytes=c.canonical(dict(identity=identity,status="FAILED",observed=None))
            ev=publish_evidence(evidence_bytes)
            c.need(ev==b.sha(evidence_bytes),"failure published evidence drift")
            b.finish(db,raw,anchor,path,identity,b.sha(res),"FAILED",observed,ev,
                     read_blob=read_blob,admit_arm=admit_arm,verify_terminal=verify_terminal)
        raise
