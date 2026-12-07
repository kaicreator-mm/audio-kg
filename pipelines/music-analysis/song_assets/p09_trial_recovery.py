"""P09 durable local completion checkpoint and explicit retired-run reconciliation.

The existing unified stage transaction stays unchanged. A measured checkpoint
is written BEFORE the payload transaction; it cannot authorize DONE by itself.
Recovery requires the owning controller's exclusive retired-attempt authority
and a separately validated payload/origin. No retry or budget refund.
"""
import json
import sap_v2_contract as c
import pipeline_v2_trial_budget as b
from knowledge_consumption import integrity

FORMAT="audio-kg-local-completion-checkpoint/1"
def initialize(db):
    with b.atomic(db):
        db.execute("""CREATE TABLE IF NOT EXISTS sap_v2_trial_checkpoint(
            arm TEXT NOT NULL, identity TEXT NOT NULL, reservation TEXT NOT NULL,
            evidence TEXT NOT NULL, body BLOB NOT NULL,
            PRIMARY KEY(arm,identity),
            FOREIGN KEY(arm,identity) REFERENCES sap_v2_trial_reservation(arm,identity))""")

def save(db,anchor,identity,res,inp,payload,observed,*,publish_evidence,read_blob):
    r=json.loads(res);rh=b.sha(res);b.budget(observed)
    c.need(r["arm_sha256"]==anchor and r["identity_sha256"]==identity,"checkpoint reservation")
    ev=c.canonical(dict(identity=identity,payload_sha256=integrity.digest(payload),observed=observed))
    eh=publish_evidence(ev)
    c.need(eh==b.sha(ev) and read_blob(eh)==ev,"checkpoint actual evidence")
    raw=c.canonical(dict(format=FORMAT,arm_sha256=anchor,identity_sha256=identity,reservation_sha256=rh,
        input_sha256=integrity.digest(inp),payload_sha256=integrity.digest(payload),observed=observed,evidence_sha256=eh))
    with b.atomic(db):
        row=db.execute("SELECT receipt,body,state FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(anchor,identity)).fetchone()
        c.need(row==(rh,res,"RESERVED"),"checkpoint current reservation")
        old=db.execute("SELECT reservation,evidence,body FROM sap_v2_trial_checkpoint WHERE arm=? AND identity=?",(anchor,identity)).fetchone()
        if old:c.need(old==(rh,eh,raw),"checkpoint immutable")
        else:db.execute("INSERT INTO sap_v2_trial_checkpoint VALUES(?,?,?,?,?)",(anchor,identity,rh,eh,raw))
    return raw

def reconcile(db,raw,anchor,path,inp,reservation_sha,*,read_blob,admit_arm,verify_inputs,verify_retired,verify_checkpoint,validate,publish_evidence,verify_terminal):
    """Call only while holding the owning run's exclusive execution lease.
    verify_retired authenticates a retired attempt, not mere elapsed time.
    verify_checkpoint authenticates the retained cost/evidence from that owner.
    A missing or invalid checkpoint with a committed payload stays unresolved.
    """
    import unified
    import pipeline_v2_trial_invoke as inv
    arm=b._arm(raw,anchor,path,read_blob,admit_arm)
    c.need(inp["arm_sha256"]==anchor and inp["source"]==arm["source"] and callable(verify_inputs) and verify_inputs(c.canonical(inp)) is True,"recovery input authority")
    identity=unified.identity(inv.NAME,inp);h=arm["source"]["content_sha256"]
    c.need(callable(verify_retired) and verify_retired(anchor,identity,reservation_sha) is True,"recovery retired authority")
    row=db.execute("SELECT receipt,body,state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(anchor,identity)).fetchone()
    c.need(row is not None and row[0]==reservation_sha and b.sha(row[1])==reservation_sha,"recovery reservation")
    r=json.loads(row[1])
    c.need(r["arm_sha256"]==anchor and r["identity_sha256"]==identity and r["child_sha256"]==inp["child_sha256"] and r["recipe_sha256"]==inp["recipe_sha256"] and r["stage"]==inp["stage"],"recovery attempt scope")
    # Never infer a committed payload from an orphaned companion table.
    exists=[db.execute("SELECT 1 FROM "+table+" WHERE content_sha=? AND name=? AND identity=?",(h,inv.NAME,identity)).fetchone() is not None for table in ("stage","stage_binding","stage_origin")]
    c.need(all(exists) or not any(exists),"recovery partial payload binding")
    cp=db.execute("SELECT reservation,evidence,body FROM sap_v2_trial_checkpoint WHERE arm=? AND identity=?",(anchor,identity)).fetchone()
    observed=None;payload=None
    if cp:
        rh,eh,cb=cp;z=json.loads(cb)
        c.need(c.canonical(z)==cb and z["format"]==FORMAT and rh==reservation_sha==z["reservation_sha256"] and eh==z["evidence_sha256"] and z["arm_sha256"]==anchor and z["identity_sha256"]==identity and z["input_sha256"]==integrity.digest(inp),"recovery checkpoint binding")
        ev=read_blob(eh);observed=b.budget(z["observed"])
        c.need(isinstance(ev,bytes) and b.sha(ev)==eh and ev==c.canonical(dict(identity=identity,payload_sha256=z["payload_sha256"],observed=observed)),"recovery checkpoint evidence")
        c.need(callable(verify_checkpoint) and verify_checkpoint(cb,ev) is True,"recovery checkpoint authority")
    if all(exists):
        c.need(cp is not None,"recovery committed payload lacks measured checkpoint")
        payload,actual=integrity.read(db,h,inv.NAME,identity,unified.identity)
        integrity.check_history(db,h,inv.NAME,identity,payload,unified.identity)
        c.need(actual==inp and integrity.digest(payload)==z["payload_sha256"] and validate(payload) is True,"recovery actual payload")
        state="DONE"
    else:
        state="INTERRUPTED"
        # No payload may be published. Even if a measured checkpoint exists,
        # preserve its costs and evidence; no substitute data or redispatch.
        ev=c.canonical(dict(format="audio-kg-local-interrupted/1",identity=identity,reservation_sha256=reservation_sha,
            checkpoint_sha256=b.sha(cp[2]) if cp else None,checkpoint_evidence_sha256=cp[1] if cp else None,observed=observed))
        eh=publish_evidence(ev);c.need(eh==b.sha(ev) and read_blob(eh)==ev,"recovery interruption evidence")
    t=b.finish(db,raw,anchor,path,identity,reservation_sha,state,observed,eh,read_blob=read_blob,admit_arm=admit_arm,verify_terminal=verify_terminal)
    # finish can persist OVERRUN even when the measured payload exists.
    # Never return that payload as a usable completion.
    return (payload if json.loads(t)["state"]=="DONE" else None),t
