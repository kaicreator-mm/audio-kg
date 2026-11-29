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
def read(db,h,n,i,identity=None):
    try:
        row=db.execute("SELECT s.payload,b.inputs,b.payload_sha256 FROM stage s JOIN stage_binding b USING(content_sha,name,identity) WHERE s.content_sha=? AND s.name=? AND s.identity=?",(h,n,i)).fetchone()
    except Exception as e:raise ValueError("original stage binding missing") from e
    if not row:raise ValueError("original stage binding missing")
    p,inputs=json.loads(row[0]),json.loads(row[1])
    if digest(p)!=row[2] or (identity is not None and identity(n,inputs)!=i):raise ValueError("stage integrity drift")
    return p,inputs
