"""R7 source-bound whole-song structural candidate evidence; no new audio access."""
import json,math,sqlite3,unittest
import sap
import v02_batch3_feedback as fb
from v02_candidate_fusion import need
from v02_e03_whole import match
ROUTES=("raw_cqt","raw_stft")
def verify_whole(r,v,pin):
    z=r["whole"];clock=r["clock"];N=clock["frame_count"];R=clock["sample_rate_hz"]
    need(v["section"]==0 and z["format"]=="audio-kg-r7-whole-pair/1" and z["source_sha256"]==v["source_sha256"]==r["source_sha256"] and z["clock"]==clock and z["interval"]==[0,N] and z["prior_seal_sha256"]==r["original_seal_sha256"] and sap.pin(z["resampling_receipt_sha256"]) and z["native_decodes"]==z["resample_calls"]==z["acceptedClaims"]==0 and z["independent_accuracy"]=="NOT_ASSESSED","whole source and scope")
    need(set(z["structures"])==set(z["novelty"])==set(z["temporal"])==set(ROUTES),"whole routes")
    summary=dict(duration_seconds=N/R,recurrence={},novelty={},temporal={},comparisons={})
    for k in ROUTES:
        s=z["structures"][k];a=fb.structure(s,0,N)
        t=z["novelty"][k];frames=[q["frame"] for q in t["boundaries"]]
        need(t["format"]=="audio-kg-r7-checkerboard-novelty/1" and t["section_truth"]=="NOT_ASSESSED" and t["state"] in ("CANDIDATE","INSUFFICIENT_FEATURES") and 0<=t["evaluated_centers"]<=t["usable_blocks"]<=t["blocks"] and frames==sorted(set(frames)) and all(type(x)is int and 0<x<N for x in frames),"novelty geometry")
        threshold=t["threshold"]
        need((t["evaluated_centers"]>0)==(t["state"]=="CANDIDATE") and ((threshold is None)==(t["evaluated_centers"]==0)),"novelty state")
        need(threshold is None or type(threshold) in (float,int) and math.isfinite(threshold) and .10<=threshold<=1.000001,"novelty threshold")
        for q in t["boundaries"]:need(threshold is not None and math.isfinite(q["novelty"]) and threshold<=q["novelty"]<=1.000001 and bool(q["scales"]) and set(q["scales"])<={4,8},"novelty scores")
        u=z["temporal"][k];counts=u["paired_counts"];left=u["matched_baseline"];right=u["temporal"]
        need(u["section_truth"]=="NOT_ASSESSED" and set(counts)=={"both_high","baseline_only","temporal_only","both_low"} and all(type(x)is int and x>=0 for x in counts.values()),"temporal counts")
        need(sum(counts.values())==left["eligible_pairs"]==right["eligible_pairs"] and counts["both_high"]+counts["baseline_only"]==left["high_pairs"] and counts["both_high"]+counts["temporal_only"]==right["high_pairs"],"temporal parity")
        for q in (left,right):
            need(q["section_truth"]=="NOT_ASSESSED" and q["sequence_candidates_total"]>=len(q["sequence_candidates"]) and len(q["sequence_candidates"])<=20,"sequence bounds")
            for row in q["sequence_candidates"]:need(0<=row["a"][0]<row["a"][1]<=row["b"][0]<row["b"][1]<=N and row["blocks"]>=3,"sequence scope")
        summary["recurrence"][k]=dict(boundaries=len(a["boundaries"]),repetition_pairs=len(a["repetition_pairs"]))
        summary["novelty"][k]=dict(boundaries=len(frames),evaluated_centers=t["evaluated_centers"],state=t["state"])
        summary["temporal"][k]=dict(paired_counts=counts,baseline_sequences=left["sequence_candidates_total"],temporal_sequences=right["sequence_candidates_total"])
        summary["comparisons"][k]=match(a["boundaries"],frames,R)
    summary["comparisons"]["novelty_cqt_stft"]=match([x["frame"] for x in z["novelty"]["raw_cqt"]["boundaries"]],[x["frame"] for x in z["novelty"]["raw_stft"]["boundaries"]],R)
    need(summary==z["summary"],"whole summary parity")
    need(set(z["seconds"])=={"cqt","stft","recurrence_both","temporal_both","novelty_both"} and all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in z["seconds"].values()),"whole costs")
    return dict(ordinal=v["ordinal"],source_sha256=v["source_sha256"],clock=clock,seal_sha256=z["prior_seal_sha256"],evidence_sha256=pin,head=v["head"],body=dict(interval=z["interval"],structures=z["structures"],temporal_diagnostics=z["temporal"],novelty=z["novelty"],summary=summary,seconds=z["seconds"],resampling_receipt_sha256=z["resampling_receipt_sha256"]))
def aggregate(rows):
    obs=[r["body"]["summary"] for r in rows]
    def sums(items):return {k:sum(x[k] for x in items) for k in items[0] if type(items[0][k]) is int}
    need(bool(obs),"whole observations")
    return dict(sources=len(rows),duration_seconds=sum(x["duration_seconds"] for x in obs),recurrence={k:sums([x["recurrence"][k] for x in obs]) for k in ROUTES},novelty={k:sums([x["novelty"][k] for x in obs]) for k in ROUTES},temporal={k:dict(paired_counts=sums([x["temporal"][k]["paired_counts"] for x in obs]),baseline_sequences=sum(x["temporal"][k]["baseline_sequences"] for x in obs),temporal_sequences=sum(x["temporal"][k]["temporal_sequences"] for x in obs)) for k in ROUTES},comparisons={k:{q:sum(x["comparisons"][k][q] for x in obs) for q in ("left","right","matched","left_only","right_only")} for k in (*ROUTES,"novelty_cqt_stft")},component_seconds={k:sum(r["body"]["seconds"][k] for r in rows) for k in rows[0]["body"]["seconds"]},truth="NOT_ASSESSED",scope="FULL_SONG_CANDIDATE_STRUCTURE")
def persist(db,rows):
    need(len(rows)==db.execute("SELECT count(*) FROM song").fetchone()[0] and len({r["ordinal"] for r in rows})==len(rows),"full valid denominator")
    with db:
        for r in rows:
            n=r["ordinal"];s=db.execute("SELECT s.source_sha256,s.seal_sha256,s.clock_json,i.evidence_sha256,i.source_head FROM song s JOIN interval i USING(ordinal) WHERE s.ordinal=? AND i.section=0",(n,)).fetchone()
            need(s is not None and s[:2]==(r["source_sha256"],r["seal_sha256"]) and json.loads(s[2])==r["clock"] and s[3:]==(r["evidence_sha256"],r["head"]),"whole database bind")
            db.execute("INSERT INTO whole VALUES(?,?,?,?)",(n,r["evidence_sha256"],r["head"],json.dumps(r["body"],sort_keys=True,allow_nan=False)))
            need(json.loads(db.execute("SELECT result_json FROM whole WHERE ordinal=?",(n,)).fetchone()[0])==r["body"],"whole readback")
    need(db.execute("PRAGMA integrity_check").fetchone()==("ok",) and not db.execute("PRAGMA foreign_key_check").fetchall(),"whole integrity")
    return aggregate(rows)
def add_findings(db,v,n):
    row=db.execute("SELECT evidence_sha256,result_json FROM whole WHERE ordinal=?",(n,)).fetchone()
    need(row is not None,"whole evidence")
    z=json.loads(row[1]);d=v["dimensions"]["structure"];need(d["state"]=="CANDIDATE_TECHNICAL" and len(d["findings"])==2,"retained temporal findings")
    for k in ROUTES:
        ref=dict(table="whole",ordinal=n,route=k,method="checkerboard_novelty",receipt_sha256=row[0])
        t=z["novelty"][k]
        d["findings"].append(dict(state="CANDIDATE_TECHNICAL" if t["state"]=="CANDIDATE" else "ABSTAIN",interval=z["interval"],evidence=ref,observation=dict(boundaries=t["boundaries"],comparison=z["summary"]["comparisons"][k],evaluated_centers=t["evaluated_centers"],state=t["state"]),limits="whole-song candidate change boundaries, not verse/chorus/section truth"))
        if t["boundaries"]:
            v["conditional_actions"].append(dict(kind="VERIFY_STRUCTURE_BOUNDARIES",state="CONDITIONAL_NOT_QUALIFIED",evidence=ref,interval=z["interval"],instruction="Listen around the candidate change boundaries and compare repeated passages before editing or arranging; do not assign automatic section labels."))
class Tests(unittest.TestCase):
    def test_match(self):
        self.assertEqual(match([10,20],[11,50],1)["matched"],1)
    def test_consume(self):
        db=sqlite3.connect(":memory:")
        try:
            db.execute("CREATE TABLE whole(ordinal INTEGER,evidence_sha256 TEXT,result_json TEXT)")
            z=dict(interval=[0,100],novelty={k:dict(state="CANDIDATE",boundaries=[dict(frame=50)],evaluated_centers=1) for k in ROUTES},summary=dict(comparisons={k:{} for k in ROUTES}))
            db.execute("INSERT INTO whole VALUES(?,?,?)",(1,"p",json.dumps(z)))
            v=dict(dimensions=dict(structure=dict(state="CANDIDATE_TECHNICAL",findings=[{},{}])),conditional_actions=[])
            add_findings(db,v,1);self.assertEqual(len(v["dimensions"]["structure"]["findings"]),4);self.assertEqual(len(v["conditional_actions"]),2)
        finally:db.close()
    def test_source_rejection(self):
        with self.assertRaises((ValueError,KeyError)):verify_whole(dict(whole={},clock=dict(frame_count=20,sample_rate_hz=1)),dict(section=1),"p")
if __name__=="__main__":unittest.main(verbosity=2)
