"""Consume verified whole, production and timbre evidence on the same native grid."""
import json,time,collections,unittest,sqlite3
import r11_alignment as alg
from v02_candidate_fusion import need
def derive(db,n):
    a=db.execute("SELECT w.evidence_sha256,w.result_json,p.evidence_sha256,p.body,t.evidence_sha256,t.body FROM whole w JOIN production p USING(ordinal) JOIN timbre t USING(ordinal) WHERE w.ordinal=?",(n,)).fetchone()
    need(a is not None and a[0]==a[2]==a[4],"same source evidence receipt")
    return alg.observe(*(json.loads(a[k]) for k in (1,3,5))),a[0]
def reopen(db,n):
    q=db.execute("SELECT evidence_sha256,body FROM alignment WHERE ordinal=?",(n,)).fetchone();z,pin=derive(db,n)
    need(q is not None and q[0]==pin and json.loads(q[1])==z,"alignment exact replay")
    return z,pin
def persist(db):
    ids=[r[0] for r in db.execute("SELECT ordinal FROM song ORDER BY ordinal")];need(bool(ids),"sources")
    db.execute("CREATE TABLE alignment(ordinal INTEGER PRIMARY KEY,evidence_sha256 TEXT NOT NULL,body TEXT NOT NULL,FOREIGN KEY(ordinal) REFERENCES song)")
    counts=collections.Counter();seconds=0.
    with db:
        for n in ids:
            tick=time.monotonic();z,pin=derive(db,n);seconds+=time.monotonic()-tick
            db.execute("INSERT INTO alignment VALUES(?,?,?)",(n,pin,json.dumps(z,sort_keys=True,allow_nan=False)));reopen(db,n);counts.update(z["summary"])
    need(db.execute("PRAGMA integrity_check").fetchone()==("ok",) and not db.execute("PRAGMA foreign_key_check").fetchall(),"alignment integrity")
    return dict(sources=len(ids),summary=dict(counts),component_seconds=seconds,truth="NOT_ASSESSED",scope="CANDIDATE_COINCIDENCE_NOT_SECTION_TRUTH")
def add_findings(db,v,n):
    z,pin=reopen(db,n);ref=dict(table="alignment",ordinal=n,receipt_sha256=pin)
    state="CANDIDATE_TECHNICAL" if z["summary"]["fusion"] or z["summary"]["structure"] else "ABSTAIN"
    d=v["dimensions"]["overall"];need(d["state"]=="MISSING" and not d["findings"],"new overall candidate")
    if state=="CANDIDATE_TECHNICAL":d["state"]=state
    d["findings"].append(dict(state=state,interval=z["interval"],evidence=ref,observation=z["summary"],limits="coincident candidate changes, not verified sections or musical quality; dynamics and spectral evidence share inputs"))
    v["conditional_actions"].append(dict(kind="VERIFY_ALIGNED_CHANGE_CANDIDATES",state="CONDITIONAL_NOT_QUALIFIED",evidence=ref,interval=z["interval"],instruction="Listen to the aligned candidate positions before assigning section or arrangement labels; retain single-domain changes and unavailable evidence."))
class Tests(unittest.TestCase):
    def test_persist(self):
        w,p,t=alg.Tests().fixture();db=sqlite3.connect(":memory:")
        try:
            db.executescript("PRAGMA foreign_keys=ON;CREATE TABLE song(ordinal INTEGER PRIMARY KEY);INSERT INTO song VALUES(1);CREATE TABLE whole(ordinal INTEGER,evidence_sha256 TEXT,result_json TEXT);CREATE TABLE production(ordinal INTEGER,evidence_sha256 TEXT,body TEXT);CREATE TABLE timbre(ordinal INTEGER,evidence_sha256 TEXT,body TEXT);")
            for table,body in (("whole",w),("production",p),("timbre",t)):db.execute("INSERT INTO "+table+" VALUES(?,?,?)",(1,"p",json.dumps(body)))
            self.assertEqual(persist(db)["summary"]["fusion"],2);self.assertEqual(reopen(db,1)[1],"p")
            v=dict(dimensions=dict(overall=dict(state="MISSING",findings=[])),conditional_actions=[]);add_findings(db,v,1);self.assertEqual(v["dimensions"]["overall"]["state"],"CANDIDATE_TECHNICAL")
            db.execute("UPDATE timbre SET evidence_sha256='wrong'")
            with self.assertRaises(ValueError):reopen(db,1)
        finally:db.close()
if __name__=="__main__":unittest.main(verbosity=2)
