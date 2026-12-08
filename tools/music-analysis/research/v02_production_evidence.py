"""Native-clock full-mix production evidence and actual song consumer."""
import json,math,sqlite3,unittest
import sap
import r8_production_pair as alg
from v02_candidate_fusion import need
def verify(r,v,pin):
    z=r["production"];clock=r["clock"];N=clock["frame_count"];R=clock["sample_rate_hz"];M=sap.mapped(N,R,alg.RATE)
    need(v["section"]==0 and z["format"]=="audio-kg-r8-production-pair/1" and z["source_sha256"]==v["source_sha256"]==r["source_sha256"] and z["clock"]==clock and z["interval"]==[0,N] and z["prior_seal_sha256"]==r["original_seal_sha256"] and z["resampling_receipt_sha256"]==r["whole"]["resampling_receipt_sha256"] and z["scope"]=="RELATIVE_DIGITAL_LEVEL_NOT_LUFS_OR_SPL" and z["truth"]=="NOT_ASSESSED","production source")
    spans=[[sap.mapped(a,alg.RATE,R),N if a+alg.RATE>=M else sap.mapped(a+alg.RATE,alg.RATE,R)] for a in range(0,M,alg.RATE)]
    rows=z["rows"];need(len(rows)==len(spans) and all(type(x)is list and len(x)==4 for x in rows) and [x[:2] for x in rows]==spans,"production native tiling")
    for row in rows:
        need(all(x is None or type(x) in (int,float) and math.isfinite(x) for x in row[2:]),"finite level")
    need(alg.summarize(rows)==z["summary"],"production summary")
    d=z["diagnostics"];need(type(d["resampled_sample_peak"]) in (float,int) and math.isfinite(d["resampled_sample_peak"]) and d["resampled_sample_peak"]>=0 and (d["crest_db"] is None or math.isfinite(d["crest_db"]) and d["crest_db"]>=-1e-7),"peak/crest")
    st=d["stereo"];need((st is None)==(clock["source_channels"]==1) and (st is None or st["side_energy_fraction"] is None or 0<=st["side_energy_fraction"]<=1),"stereo scope")
    need(set(z["seconds"])=={"rms","weighted","diagnostics"} and all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in z["seconds"].values()),"component times")
    return dict(ordinal=v["ordinal"],source_sha256=v["source_sha256"],evidence_sha256=pin,body=z)
def aggregate(rows):
    data=[r["body"] for r in rows];need(bool(data),"production sources");ss=[x["summary"] for x in data]
    return dict(sources=len(data),blocks=sum(s["blocks"] for s in ss),paired_transitions=sum(s["paired_transitions"] for s in ss),changes={k:sum(s["changes"][k] for s in ss) for k in ss[0]["changes"]},valid_blocks={k:sum(s[k]["valid"] for s in ss) for k in ("rms","weighted")},component_seconds={k:sum(x["seconds"][k] for x in data) for k in data[0]["seconds"]},scope="RELATIVE_DIGITAL_LEVEL_NOT_LUFS_OR_SPL",truth="NOT_ASSESSED")
def persist(db,rows):
    need(len(rows)==db.execute("SELECT count(*) FROM song").fetchone()[0] and len({x["ordinal"] for x in rows})==len(rows),"production denominator")
    db.execute("CREATE TABLE production(ordinal INTEGER PRIMARY KEY,evidence_sha256 TEXT NOT NULL,body TEXT NOT NULL,FOREIGN KEY(ordinal) REFERENCES song)")
    with db:
        for r in rows:
            n=r["ordinal"];z=r["body"];q=db.execute("SELECT s.source_sha256,s.seal_sha256,s.clock_json,i.evidence_sha256 FROM song s JOIN interval i USING(ordinal) WHERE s.ordinal=? AND i.section=0",(n,)).fetchone()
            need(q is not None and q[:2]==(r["source_sha256"],z["prior_seal_sha256"]) and json.loads(q[2])==z["clock"] and q[3]==r["evidence_sha256"],"production database bind")
            db.execute("INSERT INTO production VALUES(?,?,?)",(n,r["evidence_sha256"],json.dumps(z,sort_keys=True,allow_nan=False)))
            need(json.loads(db.execute("SELECT body FROM production WHERE ordinal=?",(n,)).fetchone()[0])==z,"production readback")
    need(db.execute("PRAGMA integrity_check").fetchone()==("ok",) and not db.execute("PRAGMA foreign_key_check").fetchall(),"production integrity")
    return aggregate(rows)
def add_findings(db,v,n):
    q=db.execute("SELECT evidence_sha256,body FROM production WHERE ordinal=?",(n,)).fetchone();need(q is not None,"production row")
    z=json.loads(q[1]);need(z["source_sha256"]==v["anchor"]["source_sha256"],"production identity")
    ref=dict(table="production",ordinal=n,receipt_sha256=q[0]);d=v["dimensions"]["production"]
    need(d["state"]=="MISSING" and not d["findings"],"production initial")
    d.update(state="CANDIDATE_TECHNICAL",findings=[dict(state="CANDIDATE_TECHNICAL",interval=z["interval"],evidence=ref,observation=dict(summary=z["summary"],diagnostics=z["diagnostics"]),limits="relative digital levels on resampled mix; no LUFS, SPL, true peak, mastering quality or professional judgment")])
    v["conditional_actions"].append(dict(kind="VERIFY_PRODUCTION_DYNAMICS",state="CONDITIONAL_NOT_QUALIFIED",evidence=ref,interval=z["interval"],instruction="Listen to candidate dynamic contrasts and stereo balance; do not infer mastering quality or apply normalization from these proxies alone."))
class Tests(unittest.TestCase):
    def test_consumer(self):
        db=sqlite3.connect(":memory:")
        try:
            db.execute("CREATE TABLE production(ordinal INTEGER,evidence_sha256 TEXT,body TEXT)")
            z=dict(source_sha256="s",interval=[0,20],summary={},diagnostics={})
            db.execute("INSERT INTO production VALUES(?,?,?)",(1,"p",json.dumps(z)))
            v=dict(anchor=dict(source_sha256="s"),dimensions=dict(production=dict(state="MISSING",findings=[])),conditional_actions=[])
            add_findings(db,v,1);self.assertEqual(len(v["dimensions"]["production"]["findings"]),1)
        finally:db.close()
    def test_reject(self):
        with self.assertRaises((ValueError,KeyError)):verify(dict(production={},clock=dict(frame_count=20,sample_rate_hz=1)),dict(section=1),"p")
if __name__=="__main__":unittest.main(verbosity=2)
