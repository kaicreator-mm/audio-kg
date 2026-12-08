"""Source-bound R10 mixed spectral-change candidate consumption."""
import json,math,sqlite3,unittest
import sap
import r10_timbre_pair as alg
from v02_candidate_fusion import need
def verify(r,v,pin):
    z=r["timbre"];p=r["production"];w=r["whole"]
    need(v["section"]==0 and z["format"]=="audio-kg-r10-timbre-pair/1" and z["source_sha256"]==v["source_sha256"]==w["source_sha256"]==p["source_sha256"] and z["clock"]==w["clock"]==p["clock"]==r["clock"] and z["interval"]==w["interval"]==p["interval"] and z["prior_seal_sha256"]==w["prior_seal_sha256"]==r["original_seal_sha256"] and z["resampling_receipt_sha256"]==w["resampling_receipt_sha256"]==p["resampling_receipt_sha256"] and z["scope"]=="MIX_SPECTRAL_CHANGE_NOT_INSTRUMENT_IDENTITY" and z["truth"]=="NOT_ASSESSED","timbre binding")
    rows=z["rows"];need(len(rows)==len(p["rows"]) and [x[:2] for x in rows]==[x[:2] for x in p["rows"]] and rows[0][2:]==[None,None],"matched production grid")
    for q in rows:
        need(len(q)==4 and (q[2] is None)==(q[3] is None) and (q[2] is None or all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in q[2:]) and q[2]<=1),"change scores")
    need(z["summary"]==alg.summarize(rows) and set(z["seconds"])=={"band","cepstral"} and all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in z["seconds"].values()),"summary and costs")
    return dict(ordinal=v["ordinal"],source_sha256=v["source_sha256"],evidence_sha256=pin,body=z)
def aggregate(rows):
    need(bool(rows),"timbre sources");zs=[r["body"] for r in rows];ss=[z["summary"] for z in zs]
    return dict(sources=len(rows),blocks=sum(s["blocks"] for s in ss),transitions=sum(s["transitions"] for s in ss),counts={k:sum(s["counts"][k] for s in ss) for k in ss[0]["counts"]},component_seconds={k:sum(z["seconds"][k] for z in zs) for k in zs[0]["seconds"]},truth="NOT_ASSESSED",scope="MIX_SPECTRAL_CHANGE_NOT_INSTRUMENT_IDENTITY")
def persist(db,rows):
    need(len(rows)==db.execute("SELECT count(*) FROM song").fetchone()[0] and len({r["ordinal"] for r in rows})==len(rows),"timbre denominator")
    db.execute("CREATE TABLE timbre(ordinal INTEGER PRIMARY KEY,evidence_sha256 TEXT NOT NULL,body TEXT NOT NULL,FOREIGN KEY(ordinal) REFERENCES song)")
    with db:
        for r in rows:
            n=r["ordinal"];z=r["body"];q=db.execute("SELECT s.source_sha256,s.seal_sha256,s.clock_json,i.evidence_sha256 FROM song s JOIN interval i USING(ordinal) WHERE s.ordinal=? AND i.section=0",(n,)).fetchone()
            need(q is not None and q[:2]==(r["source_sha256"],z["prior_seal_sha256"]) and json.loads(q[2])==z["clock"] and q[3]==r["evidence_sha256"],"timbre db binding")
            db.execute("INSERT INTO timbre VALUES(?,?,?)",(n,r["evidence_sha256"],json.dumps(z,sort_keys=True,allow_nan=False)))
            need(json.loads(db.execute("SELECT body FROM timbre WHERE ordinal=?",(n,)).fetchone()[0])==z,"timbre readback")
    need(db.execute("PRAGMA integrity_check").fetchone()==("ok",) and not db.execute("PRAGMA foreign_key_check").fetchall(),"timbre integrity")
    return aggregate(rows)
def add_findings(db,v,n):
    q=db.execute("SELECT evidence_sha256,body FROM timbre WHERE ordinal=?",(n,)).fetchone();need(q is not None,"timbre row")
    z=json.loads(q[1]);need(z["source_sha256"]==v["anchor"]["source_sha256"],"timbre identity")
    ref=dict(table="timbre",ordinal=n,receipt_sha256=q[0]);d=v["dimensions"]["arrangement"]
    state="CANDIDATE_TECHNICAL" if z["summary"]["transitions"]>z["summary"]["counts"]["abstain"] else "ABSTAIN"
    if d["state"]=="MISSING" and state=="CANDIDATE_TECHNICAL":d["state"]=state
    d["findings"].append(dict(state=state,interval=z["interval"],evidence=ref,observation=z["summary"],limits="mixed-spectrum changes; possible pitch, EQ, dynamics or texture changes, not verified instruments or arrangement"))
    v["conditional_actions"].append(dict(kind="VERIFY_TEXTURE_CHANGE_BEFORE_ARRANGEMENT_REUSE",state="CONDITIONAL_NOT_QUALIFIED",evidence=ref,interval=z["interval"],instruction="Listen at source-bound candidate changes before attributing them to arrangement, instrumentation or timbre."))
class Tests(unittest.TestCase):
    def test_consumer(self):
        db=sqlite3.connect(":memory:")
        try:
            db.execute("CREATE TABLE timbre(ordinal INTEGER,evidence_sha256 TEXT,body TEXT)")
            z=dict(source_sha256="s",interval=[0,20],summary=dict(transitions=2,counts=dict(abstain=1)))
            db.execute("INSERT INTO timbre VALUES(?,?,?)",(1,"p",json.dumps(z)))
            v=dict(anchor=dict(source_sha256="s"),dimensions=dict(arrangement=dict(state="MISSING",findings=[])),conditional_actions=[])
            add_findings(db,v,1);self.assertEqual(v["dimensions"]["arrangement"]["state"],"CANDIDATE_TECHNICAL")
        finally:db.close()
if __name__=="__main__":unittest.main(verbosity=2)
