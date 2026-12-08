"""Source-native rhythm candidate consumer; no new DSP or inferred musical truth."""
import math,json,collections,statistics,unittest,sqlite3
from v02_candidate_fusion import need,fuse
from v02_cost_policy import RAW
from v02_r4_gap_policy import semantic
REASONS={"CONSISTENT_PULSE","HALF_DOUBLE_AMBIGUITY","INSUFFICIENT_PULSE","GRID_PERIODICITY_CONFLICT","IRREGULAR_GRID"}
def verify_interval(r,v,pin):
    lo,hi=r["interval"];rate=v["rate"];z=r["rhythm"];beats=z["beats"];peaks=z["periodicity"];reason=r["adaptive"]["reason"]
    need(z["truth"]=="NOT_ASSESSED" and type(beats) is list and len(beats)<=2000 and all(type(x)is int and lo<=x<hi for x in beats) and beats==sorted(set(beats)),"beat candidate coordinates")
    need(type(peaks)is list and len(peaks)<=5 and all(set(x)=={"bpm","autocorrelation"} and all(type(y) in (int,float) and math.isfinite(y) for y in x.values()) and 60<=x["bpm"]<=190 and 0<=x["autocorrelation"]<=1 for x in peaks),"periodicity geometry")
    need(reason in REASONS and r["adaptive"]["eligible"]==(reason=="CONSISTENT_PULSE"),"routing reason")
    gaps=[b-a for a,b in zip(beats,beats[1:])];median=statistics.median(gaps) if gaps else None
    rr=dict(ordinal=v["ordinal"],section=v["section"],lo=lo,hi=hi,rate=rate,evidence_sha256=pin,beats=beats,periodicity=peaks,reason=reason,eligible=r["adaptive"]["eligible"],grid_median_interval_bpm=60*rate/median if median else None,truth="NOT_ASSESSED")
    g=r["conditional_gap"];raw=fuse({k:r["candidate_rows"][k] for k in RAW},lo,hi)
    need(g["selected"]==(raw["state_frames"].get("ABSTAIN",0)>0) and g["raw_gap_frames"]==raw["state_frames"].get("ABSTAIN",0) and g["conditional_hpss_calls"]==int(g["selected"]) and g["audit_only_hpss_calls"]==int(not g["selected"]),"conditional call evidence")
    need(all(type(g[k]) in (int,float) and math.isfinite(g[k]) and g[k]>=0 for k in ("conditional_seconds","audit_only_seconds")),"call costs")
    return rr,dict(ordinal=v["ordinal"],section=v["section"],**g)
def check_gap(gap,preds):
    need(len(gap)==len(preds) and len({(x["ordinal"],x["section"]) for x in gap})==len(gap),"gap denominator")
    for x in gap:
        p=preds[x["ordinal"],x["section"]];rows=p["predictions"]["gap_all"]
        need(semantic(rows)==x["rows"] and x["candidate_frames"]==sum(r["end_frame"]-r["start_frame"] for r in rows if r["label"] is not None),"actual conditional parity")
def persist(db,rows):
    db.execute("CREATE TABLE rhythm(ordinal INTEGER,section INTEGER,evidence_sha256 TEXT NOT NULL,body TEXT NOT NULL,PRIMARY KEY(ordinal,section),FOREIGN KEY(ordinal,section) REFERENCES interval)")
    with db:
        for r in rows:
            n,k=r["ordinal"],r["section"]
            q=db.execute("SELECT i.lo,i.hi,i.evidence_sha256,s.clock_json FROM interval i JOIN song s USING(ordinal) WHERE i.ordinal=? AND i.section=?",(n,k)).fetchone()
            need(q is not None and q[:3]==(r["lo"],r["hi"],r["evidence_sha256"]) and json.loads(q[3])["sample_rate_hz"]==r["rate"],"rhythm source bind")
            db.execute("INSERT INTO rhythm VALUES(?,?,?,?)",(n,k,r["evidence_sha256"],json.dumps(r,sort_keys=True,allow_nan=False)))
            need(json.loads(db.execute("SELECT body FROM rhythm WHERE ordinal=? AND section=?",(n,k)).fetchone()[0])==r,"rhythm readback")
    need(db.execute("PRAGMA integrity_check").fetchone()==("ok",) and not db.execute("PRAGMA foreign_key_check").fetchall(),"rhythm integrity")
    return dict(intervals=len(rows),beat_events=sum(len(r["beats"]) for r in rows),periodicity_candidates=sum(len(r["periodicity"]) for r in rows),eligible=sum(r["eligible"] for r in rows),reasons=dict(collections.Counter(r["reason"] for r in rows)),truth="NOT_ASSESSED")
def add_findings(db,v,n):
    d=v["dimensions"]["rhythm"]
    need(d["state"]=="MISSING","separate rhythm dimension")
    for k,raw in db.execute("SELECT section,body FROM rhythm WHERE ordinal=? ORDER BY section",(n,)):
        r=json.loads(raw);ref=dict(table="rhythm",ordinal=n,section=k,receipt_sha256=r["evidence_sha256"])
        # Candidate tempo estimates may disagree; never assign a definitive BPM or meter.
        d["findings"].append(dict(state="CANDIDATE_TECHNICAL",interval=[r["lo"],r["hi"]],evidence=ref,observation=dict(beat_events=len(r["beats"]),periodicity_candidates=r["periodicity"],grid_median_interval_bpm=r["grid_median_interval_bpm"],routing_reason=r["reason"]),limits="excerpt candidates only; no verified tempo, meter, groove or beat correctness"))
        v["conditional_actions"].append(dict(kind="VERIFY_PULSE_BEFORE_ARRANGEMENT" if r["eligible"] else "RESOLVE_PULSE_AMBIGUITY",state="CONDITIONAL_NOT_QUALIFIED",evidence=ref,interval=[r["lo"],r["hi"]],instruction="Listen and confirm pulse, half/double-time and meter before applying a tempo grid or arrangement." ))
    need(bool(d["findings"]),"rhythm first scope")
    d["state"]="CANDIDATE_TECHNICAL"
class Tests(unittest.TestCase):
    def fixture(self):
        raw=[dict(start_frame=0,end_frame=20,label=None)]
        r=dict(interval=[0,20],rhythm=dict(beats=[2,5,9],periodicity=[dict(bpm=90,autocorrelation=.5)],truth="NOT_ASSESSED"),adaptive=dict(reason="INSUFFICIENT_PULSE",eligible=False),candidate_rows={k:raw for k in RAW},conditional_gap=dict(selected=True,raw_gap_frames=20,candidate_frames=0,conditional_hpss_calls=1,audit_only_hpss_calls=0,conditional_seconds=1.,audit_only_seconds=0.,rows=[dict(start_frame=0,end_frame=20,state="ABSTAIN",label=None)]))
        return r,dict(ordinal=1,section=0,rate=1)
    def test_scope(self):
        r,v=self.fixture();a,g=verify_interval(r,v,"p");self.assertEqual(a["reason"],"INSUFFICIENT_PULSE")
        r["rhythm"]["beats"]=[20]
        with self.assertRaises(ValueError):verify_interval(r,v,"p")
    def test_gap(self):
        r,v=self.fixture();a,g=verify_interval(r,v,"p")
        check_gap([g],{(1,0):dict(predictions=dict(gap_all=g["rows"]))})
        g["candidate_frames"]=1
        with self.assertRaises(ValueError):check_gap([g],{(1,0):dict(predictions=dict(gap_all=g["rows"]))})
if __name__=="__main__":unittest.main()
