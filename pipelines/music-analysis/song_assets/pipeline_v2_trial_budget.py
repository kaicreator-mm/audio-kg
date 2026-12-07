"""P09A first slice: one authorized qualification arm, durable conservative reservations.

Uses the existing unified SQLite connection. No new database, scheduler,
production qualification, process execution or measurement claims. All
reservation dimensions are charged conservatively for the arm lifetime;
peak-memory scheduling and observed-cost accounting are distinct later work.
"""
import hashlib
import json
from contextlib import contextmanager
import sap_v2_contract as c
import pipeline_v2_intent as p
import pipeline_v2_trial as trial
import pipeline_v2_qualification as q

FORMAT="audio-kg-qualification-arm/1"
P09_FORMAT="audio-kg-qualification-arm/2"
AGGREGATE_FORMAT="audio-kg-qualification-arm/3"
OPTIONAL_FORMAT="audio-kg-qualification-arm/4"
DEPENDENCIES={"prepare":(),"mix_cpu":("prepare",),"demucs":("prepare",),"stem_cpu":("demucs",)}
OPTIONAL_DEPENDENCIES={**DEPENDENCIES,"semantic":("prepare",)}
# P09 bounds apply across child, interval and recipe identity changes.
# Keep historical /1 arms and their receipts readable unchanged.
KEYS=("wall_seconds","host_bytes","gpu_bytes","output_bytes","provider_calls")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def budget(v):
    c.need(isinstance(v,dict) and set(v)==set(KEYS) and
           all(type(x) is int and x>=0 for x in v.values()),"arm budget fields")
    return v

@contextmanager
def atomic(db):
    c.need(not db.in_transaction,"outer transaction not supported")
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise

def initialize(db):
    c.need(not db.in_transaction,"outer transaction not supported")
    with atomic(db):
        db.execute("""CREATE TABLE IF NOT EXISTS sap_v2_trial_arm(
            anchor TEXT PRIMARY KEY, authority TEXT NOT NULL, source_sha TEXT NOT NULL,
            arm_ref TEXT NOT NULL, body BLOB NOT NULL, head TEXT,
            UNIQUE(authority,source_sha,arm_ref))""")
        db.execute("""CREATE TABLE IF NOT EXISTS sap_v2_trial_reservation(
            arm TEXT NOT NULL, identity TEXT NOT NULL, sequence INTEGER NOT NULL,
            receipt TEXT NOT NULL, body BLOB NOT NULL, state TEXT NOT NULL,
            terminal BLOB, PRIMARY KEY(arm,identity), UNIQUE(arm,sequence),
            FOREIGN KEY(arm) REFERENCES sap_v2_trial_arm(anchor))""")

def _arm(raw,anchor,path,read_blob,admit_arm):
    obj=q.pinned_object(raw,anchor)
    c.need(obj.get("format") in (FORMAT,P09_FORMAT,AGGREGATE_FORMAT,OPTIONAL_FORMAT) and obj.get("kind")=="QUALIFICATION_ARM"
           and set(obj)=={"format","kind","source","arm_ref","authority_sha256","children","budget"}
           and c.canonical(obj)==raw,"arm identity")
    c.need(isinstance(obj["arm_ref"],str) and obj["arm_ref"].strip(),"arm reference")
    source=obj["source"]
    c.need(p.source_identity(path,source["content_sha256"],source["source_ref"],source["group"])==source,
           "arm source drift")
    a=obj["authority_sha256"];authority=read_blob(a)
    c.need(c.pin(a) and isinstance(authority,bytes) and sha(authority)==a,"arm authority pin")
    children=obj["children"]
    c.need(isinstance(children,list) and 1<=len(children)<=32 and
           all(c.pin(x) for x in children) and len(set(children))==len(children),"arm child scope")
    budget(obj["budget"])
    if obj["format"] in (AGGREGATE_FORMAT,OPTIONAL_FORMAT):
        deps=OPTIONAL_DEPENDENCIES if obj["format"]==OPTIONAL_FORMAT else DEPENDENCIES
        stages=[];reserved=dict.fromkeys(KEYS,0)
        for h in children:
            child=read_blob(h)
            c.need(isinstance(child,bytes) and sha(child)==h,"aggregate child bytes")
            z=json.loads(child)
            c.need(z["source"]==source and z["authority_sha256"]==a and z["stage"] in deps,"aggregate child scope")
            if obj["format"]==OPTIONAL_FORMAT:
                for k,v in budget(z["budget"]).items():reserved[k]+=v
            stages.append(z["stage"])
        c.need(set(stages)==set(deps) and stages.count("prepare")==1,"aggregate native stage coverage")
        if obj["format"]==OPTIONAL_FORMAT:
            c.need(stages.count("semantic")==1,"optional semantic attempt coverage")
            # Conservative full planned-child envelope protects native spend
            # from an outstanding or failed optional provider reservation.
            c.need(all(reserved[k]<=obj["budget"][k] for k in KEYS),"optional arm full child budget")
    c.need(callable(admit_arm) and admit_arm(raw) is True,"arm not admitted")
    return obj

def open_arm(db,raw,anchor,path,*,read_blob,admit_arm):
    obj=_arm(raw,anchor,path,read_blob,admit_arm)
    with atomic(db):
        existing=db.execute("SELECT anchor,body FROM sap_v2_trial_arm WHERE authority=? AND source_sha=? AND arm_ref=?",
            (obj["authority_sha256"],obj["source"]["content_sha256"],obj["arm_ref"])).fetchone()
        if existing:
            c.need(existing==(anchor,raw),"arm lineage already bound")
        else:
            db.execute("INSERT INTO sap_v2_trial_arm VALUES(?,?,?,?,?,NULL)",
                (anchor,obj["authority_sha256"],obj["source"]["content_sha256"],obj["arm_ref"],raw))
    return anchor

def _stored(db,anchor,raw):
    row=db.execute("SELECT body,head FROM sap_v2_trial_arm WHERE anchor=?",(anchor,)).fetchone()
    c.need(row is not None and row[0]==raw,"arm not opened or drift")
    return row[1]

def reserve(db,raw,anchor,path,child,child_sha,identity,expected_head,*,read_blob,admit_arm,admit_child,admit_attempt,admit_semantic=None):
    """Return (reservation bytes, newly created). A replay is never dispatch."""
    obj=_arm(raw,anchor,path,read_blob,admit_arm)
    c.need(child_sha in obj["children"] and c.pin(identity),"child/attempt outside arm")
    ch=trial.authorize(child,child_sha,path,read_blob=read_blob,admit=admit_child)
    c.need(ch["source"]==obj["source"],"child source mismatch")
    if obj["format"] in (P09_FORMAT,AGGREGATE_FORMAT,OPTIONAL_FORMAT):
        c.need(ch["authority_sha256"]==obj["authority_sha256"],"P09 child authority mismatch")
    costs=budget(ch["budget"])
    request=dict(arm_sha256=anchor,child_sha256=child_sha,identity_sha256=identity,
                 stage=ch["stage"],recipe_sha256=ch["recipe_sha256"],reserved=costs)
    c.need(callable(admit_attempt) and admit_attempt(c.canonical(request)) is True,"attempt not admitted")
    if obj["format"]==OPTIONAL_FORMAT and ch["stage"]=="semantic":
        c.need(callable(admit_semantic) and admit_semantic(c.canonical(request)) is True,"optional semantic current preflight authority")
    with atomic(db):
        head=_stored(db,anchor,raw)
        old=db.execute("SELECT body FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(anchor,identity)).fetchone()
        if old:
            r=json.loads(old[0])
            c.need(all(r[k]==v for k,v in request.items()),"attempt identity conflict")
            return old[0],False
        c.need(head==expected_head,"stale arm head")
        used=dict.fromkeys(KEYS,0);seq=0;prior=None;attempts=[]
        for number,h,body,state in db.execute("SELECT sequence,receipt,body,state FROM sap_v2_trial_reservation WHERE arm=? ORDER BY sequence",(anchor,)):
            r=json.loads(body)
            c.need(number==seq+1 and r["previous_sha256"]==prior and sha(body)==h,"reservation chain drift")
            c.need(state!="OVERRUN","arm has resource overrun")
            for k in KEYS:used[k]+=budget(r["reserved"])[k]
            attempts.append(r);seq=number;prior=h
        c.need(prior==head,"arm head drift")
        c.need(all(used[k]+costs[k]<=obj["budget"][k] for k in KEYS),"arm aggregate budget")
        if obj["format"] in (P09_FORMAT,AGGREGATE_FORMAT,OPTIONAL_FORMAT):
            same=[v for v in attempts if v["stage"]==ch["stage"]]
            c.need(len(same)<(2 if ch["stage"] in ("demucs","mix_cpu","stem_cpu") else 1),"P09 stage attempt bound")
            c.need(all(v["child_sha256"]!=child_sha and v["recipe_sha256"]!=ch["recipe_sha256"] for v in same),"P09 child/recipe already reserved")
        if obj["format"] in (AGGREGATE_FORMAT,OPTIONAL_FORMAT):
            deps=OPTIONAL_DEPENDENCIES if obj["format"]==OPTIONAL_FORMAT else DEPENDENCIES
            # Check prerequisites under the same write transaction. A failed,
            # interrupted or uncommitted predecessor is not a usable result.
            done={}
            for h,body,state,terminal in db.execute("SELECT receipt,body,state,terminal FROM sap_v2_trial_reservation WHERE arm=?",(anchor,)):
                if state!="DONE":continue
                r=json.loads(body)
                # Semantic output is never a native dependency. Its reserved
                # costs remain charged above; do not consume semantic evidence.
                if obj["format"]==OPTIONAL_FORMAT and r["stage"]=="semantic":continue
                t=json.loads(terminal)
                c.need(t["reservation_sha256"]==h and t["state"]=="DONE" and t["observed"] is not None and c.pin(t["evidence_sha256"]),"aggregate prerequisite terminal drift")
                ev=read_blob(t["evidence_sha256"])
                c.need(isinstance(ev,bytes) and sha(ev)==t["evidence_sha256"],"aggregate prerequisite evidence drift")
                done[r["stage"]]=True
            c.need(all(done.get(k) for k in deps[ch["stage"]]),"aggregate prerequisite not DONE")
        body=c.canonical(dict(format="audio-kg-arm-reservation/1",sequence=seq+1,previous_sha256=head,**request))
        receipt=sha(body)
        db.execute("INSERT INTO sap_v2_trial_reservation VALUES(?,?,?,?,?,'RESERVED',NULL)",(anchor,identity,seq+1,receipt,body))
        db.execute("UPDATE sap_v2_trial_arm SET head=? WHERE anchor=?",(receipt,anchor))
        return body,True

def finish(db,raw,anchor,path,identity,reservation_sha,state,observed,evidence_sha,*,read_blob,admit_arm,verify_terminal):
    """Record actual terminal evidence, never refund reservation or retry automatically.
    Unknown observation stays null; actual cost must come from owning executor.
    """
    _arm(raw,anchor,path,read_blob,admit_arm)
    c.need(state in ("DONE","FAILED","INTERRUPTED") and c.pin(evidence_sha),"terminal fields")
    evidence=read_blob(evidence_sha)
    c.need(isinstance(evidence,bytes) and sha(evidence)==evidence_sha,"terminal evidence pin")
    if observed is not None:budget(observed)
    if state=="DONE":c.need(observed is not None,"done observation missing")
    with atomic(db):
        _stored(db,anchor,raw)
        row=db.execute("SELECT receipt,body,state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(anchor,identity)).fetchone()
        c.need(row is not None and row[0]==reservation_sha and sha(row[1])==reservation_sha,"terminal reservation drift")
        res=json.loads(row[1])
        over=observed is not None and any(observed[k]>res["reserved"][k] for k in KEYS)
        actual="OVERRUN" if over else state
        terminal=c.canonical(dict(format="audio-kg-arm-terminal/1",reservation_sha256=reservation_sha,
                    requested_state=state,state=actual,observed=observed,evidence_sha256=evidence_sha))
        c.need(callable(verify_terminal) and verify_terminal(terminal) is True,"terminal authority")
        if row[2]!="RESERVED":
            c.need(row[3]==terminal,"terminal immutable")
            return terminal
        db.execute("UPDATE sap_v2_trial_reservation SET state=?,terminal=? WHERE arm=? AND identity=?",
                   (actual,terminal,anchor,identity))
        return terminal
