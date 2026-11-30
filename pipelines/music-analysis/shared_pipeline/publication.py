"""Validated observations and atomic stage publication.

Same ledger layout as the producer (stage/stage_binding/stage_origin/source/
attempt/completion/completion_binding) and the same integrity module, so a
future adoption can replay both paths with one verifier. The difference is the
identity: every candidate stage binds profile, plan, context, stage, candidate
code and inputs. A stage is written in one transaction or not at all; a
completion row appears only after all three stages validated and every
before/after pin held. There is no fallback to the legacy pipeline.
"""
import time
from .contracts import STAGES,Reject,canonical,digest
from knowledge_consumption import integrity
DDL='''CREATE TABLE IF NOT EXISTS stage (content_sha TEXT NOT NULL,name TEXT NOT NULL,identity TEXT NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(content_sha,name,identity));
CREATE TABLE IF NOT EXISTS source (source_id TEXT PRIMARY KEY,content_sha TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS attempt(source_id TEXT NOT NULL,stage TEXT NOT NULL,status TEXT NOT NULL,error TEXT,updated REAL NOT NULL,PRIMARY KEY(source_id,stage));
CREATE TABLE IF NOT EXISTS completion (source_id TEXT NOT NULL,plan TEXT NOT NULL,content_sha TEXT NOT NULL,PRIMARY KEY(source_id,plan));'''
def open_db(path):
    import sqlite3,contextlib
    db=sqlite3.connect(path,timeout=30);db.execute('PRAGMA journal_mode=WAL');db.execute('PRAGMA foreign_keys=ON')
    db.executescript(DDL);integrity.create(db);return db
def stage_inputs(plan,context,runtime):
    return {'format':'shared-stage-inputs/1','plan':plan,'context':context,'cpu_packages':runtime.packages,'ffmpeg':runtime.ffmpeg_version}
def stage_identity(name,inputs,code):
    return digest({'format':'shared-stage/1','stage':name,'code':code,'inputs':inputs})
def measurement_set(stages):
    """Identity of the exact measurement set a completion binds (stage -> payload digest)."""
    return digest({n:{'identity':r['identity'],'payload_sha256':r['payload_sha256']} for n,r in sorted(stages.items())})
def publish(db,source_id,content_sha,name,inputs,code,fn,validator):
    """Compute or replay one stage. Returns (payload, receipt) with status DONE/REUSED."""
    with db:integrity.bind_source(db,source_id,content_sha)
    integrity.check_content_sources(db,content_sha)
    key=stage_identity(name,inputs,code);ident=lambda n,i:stage_identity(n,i,code)
    hit=db.execute('SELECT payload FROM stage WHERE content_sha=? AND name=? AND identity=?',(content_sha,name,key)).fetchone()
    if hit:
        try:
            out,stored=integrity.read(db,content_sha,name,key,ident)
            if stored!=inputs:raise Reject('STAGE_INPUT_DRIFT',name)
            integrity.check_history(db,content_sha,name,key,out,ident);validator(out)
        except Exception as e:
            with db:db.execute('INSERT OR REPLACE INTO attempt VALUES(?,?,?,?,?)',(source_id,name,'FAILED',type(e).__name__,time.time()))
            raise
        with db:db.execute('INSERT OR REPLACE INTO attempt VALUES(?,?,?,?,?)',(source_id,name,'REUSED',None,time.time()))
        return out,{'status':'REUSED','identity':key,'payload_sha256':integrity.digest(out),'compute_ns':0}
    import time as _t;t0=_t.perf_counter_ns()
    try:
        out=fn();compute_ns=_t.perf_counter_ns()-t0;validator(out)
        integrity.check_history(db,content_sha,name,key,out,ident);data=canonical(out)
        with db:
            db.execute('INSERT INTO stage VALUES(?,?,?,?)',(content_sha,name,key,data))
            db.execute('INSERT INTO stage_binding VALUES(?,?,?,?,?)',(content_sha,name,key,canonical(inputs),integrity.digest(out)))
            integrity.anchor(db,content_sha,name,key,source_id,inputs,out)
            db.execute('INSERT OR REPLACE INTO attempt VALUES(?,?,?,?,?)',(source_id,name,'DONE',None,time.time()))
        return out,{'status':'DONE','identity':key,'payload_sha256':integrity.digest(out),'compute_ns':compute_ns}
    except Exception as e:
        with db:db.execute('INSERT OR REPLACE INTO attempt VALUES(?,?,?,?,?)',(source_id,name,'FAILED',getattr(e,'code',type(e).__name__),time.time()))
        raise
def complete(db,source_id,plan,content_sha,context,measurement):
    """Atomic completion binding; conflicts with an existing completion are drift."""
    row=db.execute('SELECT content_sha FROM completion WHERE source_id=? AND plan=?',(source_id,plan)).fetchone()
    bind=db.execute('SELECT content_sha,context_identity FROM completion_binding WHERE source_id=? AND plan=?',(source_id,plan)).fetchone()
    if row or bind:
        if row!=(content_sha,) or bind!=(content_sha,context):raise Reject('COMPLETION_CONFLICT',{'completion':row,'binding':bind})
        return 'UNCHANGED'
    with db:
        db.execute('INSERT INTO completion VALUES(?,?,?)',(source_id,plan,content_sha))
        db.execute('INSERT INTO completion_binding VALUES(?,?,?,?)',(source_id,plan,content_sha,context))
    return 'WRITTEN'
def replay(db,source_id,plan,code,inputs_for,expect_measurement=None):
    """Re-verify a stored completion: source binding, every stage row, identity,
    payload digest and original write receipt. Returns the measurement set."""
    row=db.execute('SELECT content_sha FROM completion WHERE source_id=? AND plan=?',(source_id,plan)).fetchone()
    if not row:raise Reject('REPLAY_COMPLETION_MISSING',source_id)
    content=row[0];integrity.check_source(db,source_id,content)
    bind=db.execute('SELECT context_identity FROM completion_binding WHERE source_id=? AND plan=?',(source_id,plan)).fetchone()
    if not bind:raise Reject('REPLAY_BINDING_MISSING',source_id)
    stages={}
    for name in STAGES:
        inputs=inputs_for(bind[0]);key=stage_identity(name,inputs,code)
        out,stored=integrity.read(db,content,name,key,lambda n,i:stage_identity(n,i,code))
        if stored!=inputs:raise Reject('REPLAY_INPUT_DRIFT',name)
        stages[name]={'identity':key,'payload_sha256':integrity.digest(out)}
    if expect_measurement is not None and measurement_set(stages)!=expect_measurement:raise Reject('REPLAY_MEASUREMENT_DRIFT')
    return {'content_sha256':content,'context':bind[0],'stages':stages,'measurement':measurement_set(stages)}
