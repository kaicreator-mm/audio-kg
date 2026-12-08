"""R9 whole-song tonal candidate consumer, no inferred canonical key."""
import json,math,sqlite3,collections,unittest
import numpy as np
import r9_tonal_pair as alg
from v02_candidate_fusion import need
ROUTES=("raw_cqt","raw_stft")
def comparison(a,b):
    return "BOTH_ABSTAIN" if a is None and b is None else "HISTOGRAM_ONLY" if b is None else "TRANSITION_ONLY" if a is None else "AGREE" if a==b else "SAME_ROOT_MODE_CONFLICT" if a[0]==b[0] else "ROOT_CONFLICT"
def valid_label(v):
    return type(v)is list and len(v)==2 and type(v[0])is int and 0<=v[0]<12 and v[1] in ("maj","min")
def verify(r,v,pin):
    z=r["tonal"];w=r["whole"];need(v["section"]==0 and z["format"]=="audio-kg-r9-tonal-pair/1" and z["source_sha256"]==v["source_sha256"]==w["source_sha256"] and z["clock"]==w["clock"]==r["clock"] and z["interval"]==w["interval"] and z["prior_seal_sha256"]==w["prior_seal_sha256"]==r["original_seal_sha256"] and z["resampling_receipt_sha256"]==w["resampling_receipt_sha256"] and z["truth"]=="NOT_ASSESSED" and set(z["routes"])==set(ROUTES),"tonal source binding")
    for q in z["routes"].values():
        a,b=q["histogram"],q["transition"]
        for u in (a,b):
            need(type(u["evidence"])is int and u["evidence"]>=0 and u["state"] in ("CANDIDATE","ABSTAIN") and (valid_label(u["label"]) if u["state"]=="CANDIDATE" else u["label"] is None),"tonal state")
            need((u["best"] is None)==(u["evidence"]==0) and (u["best"] is None or valid_label(u["best"])) and (u["label"] is None or u["label"]==u["best"]),"tonal label")
            need(all(x is None or type(x) in (int,float) and math.isfinite(x) and x>=0 for x in (u["score"],u["margin"])),"tonal scores")
        need(a["state"]==("CANDIDATE" if a["evidence"] and a["score"]>=.65 and a["margin"]>=.025 else "ABSTAIN"),"histogram decision")
        counts=b["counts"];need(len(counts)==24 and all(type(x)is int and x>=0 for x in counts) and sum(counts)==b["evidence"] and 0<=b["evidence"]<=b["observed_changes"]<=b["usable_blocks"],"transition counts")
        ref=alg.rank(np.asarray(counts),2,1,evidence=sum(counts));need(all(b[k]==val for k,val in ref.items()),"transition decision")
        need(q["comparison"]==comparison(a["label"],b["label"]) and q["truth"]=="NOT_ASSESSED" and set(q["seconds"])=={"histogram","transition"} and all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in q["seconds"].values()),"paired evidence")
    return dict(ordinal=v["ordinal"],source_sha256=v["source_sha256"],evidence_sha256=pin,body=z)
def aggregate(rows):
    need(bool(rows),"tonal observations")
    out={}
    for k in ROUTES:
        qs=[r["body"]["routes"][k] for r in rows]
        out[k]=dict(comparisons=dict(collections.Counter(q["comparison"] for q in qs)),histogram_candidates=sum(q["histogram"]["label"] is not None for q in qs),transition_candidates=sum(q["transition"]["label"] is not None for q in qs),component_seconds={m:sum(q["seconds"][m] for q in qs) for m in ("histogram","transition")})
    return dict(sources=len(rows),routes=out,truth="NOT_ASSESSED",scope="WHOLE_SONG_TONAL_CANDIDATES")
def persist(db,rows):
    need(len(rows)==db.execute("SELECT count(*) FROM song").fetchone()[0] and len({r["ordinal"] for r in rows})==len(rows),"tonal denominator")
    db.execute("CREATE TABLE tonal(ordinal INTEGER PRIMARY KEY,evidence_sha256 TEXT NOT NULL,body TEXT NOT NULL,FOREIGN KEY(ordinal) REFERENCES song)")
    with db:
        for r in rows:
            n=r["ordinal"];z=r["body"];q=db.execute("SELECT s.source_sha256,s.seal_sha256,s.clock_json,i.evidence_sha256 FROM song s JOIN interval i USING(ordinal) WHERE s.ordinal=? AND i.section=0",(n,)).fetchone()
            need(q is not None and q[:2]==(r["source_sha256"],z["prior_seal_sha256"]) and json.loads(q[2])==z["clock"] and q[3]==r["evidence_sha256"],"tonal database bind")
            db.execute("INSERT INTO tonal VALUES(?,?,?)",(n,r["evidence_sha256"],json.dumps(z,sort_keys=True,allow_nan=False)))
            need(json.loads(db.execute("SELECT body FROM tonal WHERE ordinal=?",(n,)).fetchone()[0])==z,"tonal readback")
    need(db.execute("PRAGMA integrity_check").fetchone()==("ok",) and not db.execute("PRAGMA foreign_key_check").fetchall(),"tonal integrity")
    return aggregate(rows)
def add_findings(db,v,n):
    q=db.execute("SELECT evidence_sha256,body FROM tonal WHERE ordinal=?",(n,)).fetchone();need(q is not None,"tonal row")
    z=json.loads(q[1]);need(z["source_sha256"]==v["anchor"]["source_sha256"],"tonal identity")
    ref=dict(table="tonal",ordinal=n,receipt_sha256=q[0]);d=v["dimensions"]["harmony"];need(d["state"]=="CANDIDATE_TECHNICAL","existing harmony")
    state="CANDIDATE_TECHNICAL" if any(q["comparison"]!="BOTH_ABSTAIN" for q in z["routes"].values()) else "ABSTAIN"
    d["findings"].append(dict(state=state,interval=z["interval"],evidence=ref,observation=z["routes"],limits="whole mix tonal candidates only, no confirmed key, modulation, mode or harmonic function"))
    v["conditional_actions"].append(dict(kind="VERIFY_TONAL_CENTER_BEFORE_TRANSPOSE",state="CONDITIONAL_NOT_QUALIFIED",evidence=ref,interval=z["interval"],instruction="Check tonal center and mode by listening before transposing or arranging; preserve candidate disagreements and abstention."))
class Tests(unittest.TestCase):
    def test_comparison(self):
        self.assertEqual(comparison([0,"maj"],[0,"min"]),"SAME_ROOT_MODE_CONFLICT")
        self.assertEqual(comparison(None,None),"BOTH_ABSTAIN")
    def test_consumer(self):
        db=sqlite3.connect(":memory:")
        try:
            db.execute("CREATE TABLE tonal(ordinal INTEGER,evidence_sha256 TEXT,body TEXT)")
            z=dict(source_sha256="s",interval=[0,20],routes={k:dict(comparison="BOTH_ABSTAIN") for k in ROUTES})
            db.execute("INSERT INTO tonal VALUES(?,?,?)",(1,"p",json.dumps(z)))
            v=dict(anchor=dict(source_sha256="s"),dimensions=dict(harmony=dict(state="CANDIDATE_TECHNICAL",findings=[])),conditional_actions=[])
            add_findings(db,v,1);self.assertEqual(v["dimensions"]["harmony"]["findings"][0]["state"],"ABSTAIN")
        finally:db.close()
if __name__=="__main__":unittest.main(verbosity=2)
