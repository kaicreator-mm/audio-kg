"""Versioned local integrity ledger. Detects missing or inconsistent stored rows;
not a signature or protection against coordinated rewrite of the whole database.
Legacy rows without the original binding are not replay eligible.
"""
import json,hashlib
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def create(db):
    db.execute("""CREATE TABLE IF NOT EXISTS stage_binding(content_sha TEXT NOT NULL,name TEXT NOT NULL,identity TEXT NOT NULL,inputs TEXT NOT NULL,payload_sha256 TEXT NOT NULL,PRIMARY KEY(content_sha,name,identity))""")
    db.execute("""CREATE TABLE IF NOT EXISTS completion_binding(source_id TEXT NOT NULL,plan TEXT NOT NULL,content_sha TEXT NOT NULL,context_identity TEXT NOT NULL,PRIMARY KEY(source_id,plan))""")
    # Original transaction receipt separate from mutable stage/cache bindings.
    # No backfill: old or partial rows without this original write are blocked.
    db.execute("""CREATE TABLE IF NOT EXISTS stage_origin(content_sha TEXT NOT NULL,name TEXT NOT NULL,identity TEXT NOT NULL,source_id TEXT NOT NULL,receipt_sha256 TEXT NOT NULL,PRIMARY KEY(content_sha,name,identity))""")
def origin_digest(h,n,i,source,inputs,p):
    return digest({"format":"stage-origin/1","content":h,"stage":n,"identity":i,"source":source,"inputs_sha256":digest(inputs),"payload_sha256":digest(p)})
def anchor(db,h,n,i,source,inputs,p):
    db.execute("INSERT INTO stage_origin VALUES(?,?,?,?,?)",(h,n,i,source,origin_digest(h,n,i,source,inputs,p)))
def read(db,h,n,i,identity=None):
    try:
        row=db.execute("SELECT s.payload,b.inputs,b.payload_sha256 FROM stage s JOIN stage_binding b USING(content_sha,name,identity) WHERE s.content_sha=? AND s.name=? AND s.identity=?",(h,n,i)).fetchone()
    except Exception as e:raise ValueError("original stage binding missing") from e
    if not row:raise ValueError("original stage binding missing")
    p,inputs=json.loads(row[0]),json.loads(row[1])
    if digest(p)!=row[2] or (identity is not None and identity(n,inputs)!=i):raise ValueError("stage integrity drift")
    original=db.execute("SELECT source_id,receipt_sha256 FROM stage_origin WHERE content_sha=? AND name=? AND identity=?",(h,n,i)).fetchone()
    if not original:raise ValueError("original stage binding missing: write receipt")
    if original[1]!=origin_digest(h,n,i,original[0],inputs,p):raise ValueError("stage integrity drift: original write receipt")
    return p,inputs

def check_history(db,h,n,i,p,identity):
    """Do not re-anchor a conflicting stage under a newly derived context.
    Scope: same content and exact stage identity, including other source IDs.
    Original receipts detect locally altered payload + mutable companion hash.
    Historical contexts add independent cross-row binding. No signatures claimed.
    """
    if n=="knowledge_context":return
    for (ci,) in db.execute("SELECT identity FROM stage WHERE content_sha=? AND name='knowledge_context'",(h,)):
        _,inputs=read(db,h,"knowledge_context",ci,identity)
        entry=inputs.get("measurements",{}).get(n)
        if entry and entry.get("identity")==i and entry.get("payload_sha256")!=digest(p):
            raise ValueError("historical measurement drift: cache conflict")
