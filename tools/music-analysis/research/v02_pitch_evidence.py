"""Read-only source-native pitch evidence consumer, no inference of vocal melody."""
import math,json,statistics,unittest,sqlite3
import sap
import r6_pitch_pair as alg
from v02_candidate_fusion import need
COUNT=1+(20*alg.RATE-alg.FRAME)//alg.HOP
COUNTS=("frames","both_candidate","within_50_cents","octave_difference","other_difference","pyin_only","spectral_only","both_abstain","pyin_candidates","spectral_candidates")
def verify_interval(r,v,pin):
    lo,hi=r["interval"];rate=v["rate"];clock=r["clock"];z=r["pitch"]
    need(rate==clock["sample_rate_hz"] and hi-lo==20*rate and 0<=lo<hi<=clock["frame_count"],"pitch interval")
    need(z["format"]=="audio-kg-r6-mix-pitch-pair/1" and z["scope"]=="MIX_PITCH_CANDIDATES_NOT_VOCAL_MELODY" and z["truth"]=="NOT_ASSESSED","pitch scope")
    rows=z["frames"];N=clock["frame_count"]
    start,end=sap.map_interval(lo,hi,N,rate,alg.RATE,sap.mapped(N,rate,alg.RATE))
    need(end-start==20*alg.RATE and len(rows)==COUNT,"pitch frame denominator")
    expected=[sap.mapped(start+alg.FRAME//2+k*alg.HOP,alg.RATE,rate) for k in range(COUNT)]
    need(all(type(x)is list and len(x)==3 and type(x[0])is int for x in rows) and [x[0] for x in rows]==expected and all(lo<=a<hi for a in expected),"exact native center grid")
    summary=alg.summarize([x[1] for x in rows],[x[2] for x in rows])
    need(summary==z["summary"],"pitch summary readback")
    need(set(z["seconds"])=={"pyin","spectral"} and all(type(t) in (int,float) and math.isfinite(t) and t>=0 for t in z["seconds"].values()),"pitch cost")
    return dict(ordinal=v["ordinal"],section=v["section"],lo=lo,hi=hi,rate=rate,source_sha256=v["source_sha256"],evidence_sha256=pin,frames=rows,summary=summary,seconds=z["seconds"],scope=z["scope"],truth=z["truth"])
def aggregate(rows):
    def group(xs):
        d={k:sum(r["summary"][k] for r in xs) for k in COUNTS}
        return dict(intervals=len(xs),sources=len({r["ordinal"] for r in xs}),**d,component_seconds={k:sum(r["seconds"][k] for r in xs) for k in ("pyin","spectral")},both_candidate_agreement=d["within_50_cents"]/d["both_candidate"] if d["both_candidate"] else None,truth="NOT_ASSESSED")
    return dict(all=group(rows),first=group([r for r in rows if r["section"]==0]),representative=group([r for r in rows if r["section"]!=0]),scope="MIX_PITCH_CANDIDATES_NOT_VOCAL_MELODY")
def persist(db,rows):
    need(len(rows)==db.execute("SELECT count(*) FROM interval").fetchone()[0] and len({(r["ordinal"],r["section"]) for r in rows})==len(rows),"pitch denominator")
    db.execute("CREATE TABLE pitch(ordinal INTEGER,section INTEGER,evidence_sha256 TEXT NOT NULL,body TEXT NOT NULL,PRIMARY KEY(ordinal,section),FOREIGN KEY(ordinal,section) REFERENCES interval)")
    with db:
        for r in rows:
            n,k=r["ordinal"],r["section"]
            q=db.execute("SELECT i.lo,i.hi,i.evidence_sha256,s.source_sha256,s.clock_json FROM interval i JOIN song s USING(ordinal) WHERE i.ordinal=? AND i.section=?",(n,k)).fetchone()
            need(q is not None and q[:4]==(r["lo"],r["hi"],r["evidence_sha256"],r["source_sha256"]) and json.loads(q[4])["sample_rate_hz"]==r["rate"],"pitch source bind")
            db.execute("INSERT INTO pitch VALUES(?,?,?,?)",(n,k,r["evidence_sha256"],json.dumps(r,sort_keys=True,allow_nan=False)))
            need(json.loads(db.execute("SELECT body FROM pitch WHERE ordinal=? AND section=?",(n,k)).fetchone()[0])==r,"pitch readback")
    need(db.execute("PRAGMA integrity_check").fetchone()==("ok",) and not db.execute("PRAGMA foreign_key_check").fetchall(),"pitch integrity")
    return aggregate(rows)
def contour(values):
    vals=[v for v in values if v is not None]
    if not vals:return dict(candidate_frames=0,observed_candidate_hz=None,adjacent_candidate_pairs=0,adjacent_leap_over_300c=0)
    gaps=[abs(1200*math.log2(b/a)) for a,b in zip(values,values[1:]) if a is not None and b is not None]
    return dict(candidate_frames=len(vals),observed_candidate_hz=dict(min=min(vals),median=statistics.median(vals),max=max(vals)),adjacent_candidate_pairs=len(gaps),adjacent_leap_over_300c=sum(g>300 for g in gaps))
def add_findings(db,v,n):
    need("mix_pitch" not in v,"new supplemental field")
    findings=[]
    for k,raw in db.execute("SELECT section,body FROM pitch WHERE ordinal=? ORDER BY section",(n,)):
        r=json.loads(raw);need(r["source_sha256"]==v["anchor"]["source_sha256"],"consumer identity")
        ref=dict(table="pitch",ordinal=n,section=k,receipt_sha256=r["evidence_sha256"])
        s=r["summary"];state="CANDIDATE_TECHNICAL" if s["pyin_candidates"] or s["spectral_candidates"] else "ABSTAIN"
        findings.append(dict(state=state,interval=[r["lo"],r["hi"]],evidence=ref,observation=dict(paired=s,pyin=contour([x[1] for x in r["frames"]]),spectral=contour([x[2] for x in r["frames"]])),limits="mixed-signal candidate contour and range, not verified vocal F0, melody, lyrics or singer range"))
        v["conditional_actions"].append(dict(kind="VERIFY_MIX_PITCH_BEFORE_MELODY_REUSE",state="CONDITIONAL_NOT_QUALIFIED",evidence=ref,interval=[r["lo"],r["hi"]],instruction="Listen or isolate the intended melodic source before using these pitch candidates; preserve octave and other disagreements; never infer vocal range or a melody from mix candidates alone."))
    need(bool(findings),"pitch first scope")
    v["mix_pitch"]=dict(state="CANDIDATE_TECHNICAL" if any(x["state"]=="CANDIDATE_TECHNICAL" for x in findings) else "ABSTAIN",findings=findings,truth="NOT_ASSESSED")
class Tests(unittest.TestCase):
    def fixture(self):
        clock=dict(sample_rate_hz=22050,frame_count=441000,source_channels=1);rows=[[alg.FRAME//2+i*alg.HOP,220.,440.] for i in range(COUNT)]
        z=dict(format="audio-kg-r6-mix-pitch-pair/1",scope="MIX_PITCH_CANDIDATES_NOT_VOCAL_MELODY",truth="NOT_ASSESSED",frames=rows,summary=alg.summarize([220.]*COUNT,[440.]*COUNT),seconds=dict(pyin=1.,spectral=.1))
        return dict(interval=[0,441000],clock=clock,pitch=z),dict(ordinal=1,section=0,rate=22050,source_sha256="s")
    def test_validate(self):
        r,v=self.fixture();z=verify_interval(r,v,"p");self.assertEqual(z["summary"]["octave_difference"],COUNT)
        r["pitch"]["frames"][2][0]+=1
        with self.assertRaises(ValueError):verify_interval(r,v,"p")
    def test_bad_summary(self):
        r,v=self.fixture();r["pitch"]["summary"]["within_50_cents"]=1
        with self.assertRaises(ValueError):verify_interval(r,v,"p")
    def test_contour(self):
        self.assertEqual(contour([220.,None,440.,440.])["adjacent_candidate_pairs"],1)
        self.assertIsNone(contour([None])["observed_candidate_hz"])
    def test_consume(self):
        r,v=self.fixture();z=verify_interval(r,v,"p");db=sqlite3.connect(":memory:")
        try:
            db.executescript("PRAGMA foreign_keys=ON;CREATE TABLE song(ordinal INTEGER PRIMARY KEY,source_sha256 TEXT,clock_json TEXT);CREATE TABLE interval(ordinal INTEGER,section INTEGER,lo INTEGER,hi INTEGER,evidence_sha256 TEXT,PRIMARY KEY(ordinal,section),FOREIGN KEY(ordinal) REFERENCES song);")
            db.execute("INSERT INTO song VALUES(?,?,?)",(1,"s",json.dumps(r["clock"])));db.execute("INSERT INTO interval VALUES(?,?,?,?,?)",(1,0,0,441000,"p"))
            self.assertEqual(persist(db,[z])["all"]["frames"],COUNT)
            a=dict(anchor=dict(source_sha256="s"),dimensions=dict(lyric_melody=dict(state="MISSING",findings=[])),conditional_actions=[])
            add_findings(db,a,1);self.assertEqual(a["dimensions"]["lyric_melody"]["state"],"MISSING");self.assertEqual(len(a["mix_pitch"]["findings"]),1)
        finally:db.close()
if __name__=="__main__":unittest.main(verbosity=2)
