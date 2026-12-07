"""R8.2: aggregate actual paired receipts, no audio or new model execution.
Separate first-interval denominator, representative intervals, agreement and truth.
SQLite is a development capability evidence projection, not canonical SAP.
"""
import argparse, collections, hashlib, json, math, pathlib, sqlite3, tempfile, unittest
from fractions import Fraction
P=pathlib.Path
ROUTES=("fixed","stft","adaptive")
PAIRS=(("fixed","stft"),("fixed","adaptive"),("stft","adaptive"))
BUCKETS=("both_abstain","left_only","right_only","both_agree","both_conflict")
def need(ok,reason):
    if not ok:raise ValueError(reason)
def read(path,pin):
    raw=path.read_bytes()
    need(hashlib.sha256(raw).hexdigest()==pin,"receipt pin")
    return json.loads(raw)
def check_rows(rows,lo,hi):
    need(bool(rows),"empty candidate rows")
    at=lo
    for r in rows:
        a,b,v=r["start_frame"],r["end_frame"],r["label"]
        need(type(a) is int and type(b) is int and a==at and a<b<=hi,"candidate row gap or overlap")
        need(v is None or (isinstance(v,list) and len(v)==2 and type(v[0]) is int and 0<=v[0]<12 and v[1] in ("maj","min")),"candidate label")
        at=b
    need(at==hi,"candidate interval end")
def overlap(left,right,lo,hi):
    check_rows(left,lo,hi);check_rows(right,lo,hi)
    out=dict.fromkeys(BUCKETS,0);i=j=0
    while i<len(left) and j<len(right):
        a,b=left[i],right[j];n=min(a["end_frame"],b["end_frame"])-max(a["start_frame"],b["start_frame"])
        need(n>0,"paired overlap")
        x,y=a["label"],b["label"]
        k="both_abstain" if x is None and y is None else "right_only" if x is None else "left_only" if y is None else "both_agree" if x==y else "both_conflict"
        out[k]+=n
        if a["end_frame"]<=b["end_frame"]:i+=1
        if b["end_frame"]<=a["end_frame"]:j+=1
    need(i==len(left) and j==len(right) and sum(out.values())==hi-lo,"paired denominator")
    return out
def scope(start):
    need(start in (21,25,29,33,37),"development wave start")
    return [(n,0) for n in range(start,start+4)]+[(start,1),(start,2)]
def load(run,pin,head):
    z=read(run/"result.private.json",pin)
    need(z["format"]=="audio-kg-r82-dev-waves/1" and z["head"]==head and z["heldout_decodes"]==z["acceptedClaims"]==0,"wave result scope")
    out=[]
    for wave in z["waves"]:
        start=wave["ordinals"][0];need(wave["ordinals"]==list(range(start,start+4)) and wave["candidate"]["calls"]==6,"wave shape")
        d=run/("wave-"+str(start))
        base=read(d/"batch-result.json",wave["batch_sha256"])
        cand=read(d/"candidate-tools/result.private.json",wave["candidate"]["result_sha256"])
        need(base["rows"]==wave["rows"] and base["actual_calls"]==8 and base["acceptedClaims"]==0,"native wave binding")
        need(cand["head"]==head and cand["batch_sha256"]==wave["batch_sha256"] and cand["acceptedClaims"]==0 and cand["independent_accuracy"]=="NOT_ASSESSED","candidate wave binding")
        need([(x["result"]["ordinal"],x["result"]["section"]) for x in cand["rows"]]==scope(start),"exact paired interval list")
        for item in cand["rows"]:
            r=item["result"];n,k=r["ordinal"],r["section"];b=base["rows"][n-start]
            need(r["source_sha256"]==b["source_sha256"] and r["clock"]==b["clock"] and r["original_seal_sha256"]==b["seal"]["seal_sha256"] and r["original_mix_terminal_sha256"]==b["terminal_sha256"][1],"candidate native lineage")
            rate=r["clock"]["sample_rate_hz"];N=r["clock"]["frame_count"];L=20*rate
            a=(0,(N-L)//2,N-L)[k]
            need(r["interval"]==[a,a+L] and N>=L and rate in (44100,48000),"native interval")
            need(r["baseline_exact"]==(k==0) and r["native_decodes"]==r["resample_calls"]==r["acceptedClaims"]==0 and r["independent_accuracy"]=="NOT_ASSESSED","candidate scope")
            rows={v:r[v+"_rows"] for v in ROUTES}
            for rr in rows.values():check_rows(rr,a,a+L)
            eligible=r["adaptive"]["supplement_executed"]
            need(type(eligible) is bool and eligible==(r["adaptive"]["route"]=="BEAT_SYNC_CQT"),"adaptive gate")
            if not eligible:need(rows["fixed"]==rows["adaptive"],"fallback drift")
            coverage={v:sum(t["end_frame"]-t["start_frame"] for t in rr if t["label"] is not None) for v,rr in rows.items()}
            pairs={x+"__"+y:overlap(rows[x],rows[y],a,a+L) for x,y in PAIRS}
            o=item["observed"];cost={q:r[q] for q in ("cqt_feature_beat_periodicity_seconds","stft_feature_only_seconds")}
            cost.update(wall_seconds=o["wall_seconds"],peak_rss=o["wait4_peak_rss_bytes"])
            need(all(type(v) in (float,int) and math.isfinite(v) and v>=0 for v in cost.values()),"cost geometry")
            out.append(dict(ordinal=n,section=k,source_sha256=r["source_sha256"],rate=rate,frames=L,coverage=coverage,pairs=pairs,eligible=eligible,reason=r["adaptive"]["reason"],cost=cost,evidence_sha256=wave["candidate"]["result_sha256"],head=head))
    return out
def aggregate(rows):
    need(rows and len({(r["ordinal"],r["section"]) for r in rows})==len(rows),"duplicate paired observations")
    first=[r for r in rows if r["section"]==0]
    need(len({r["source_sha256"] for r in first})==len(first),"duplicate source")
    def group(xs):
        seconds=sum(Fraction(r["frames"],r["rate"]) for r in xs)
        if not xs:return None
        def sec(f):return float(sum(Fraction(f(r),r["rate"]) for r in xs))
        return dict(intervals=len(xs),source_count=len({r["source_sha256"] for r in xs}),seconds=float(seconds),coverage={v:sec(lambda r:r["coverage"][v])/float(seconds) for v in ROUTES},pairs={x+"__"+y:{b:sec(lambda r:r["pairs"][x+"__"+y][b]) for b in BUCKETS} for x,y in PAIRS},eligible=sum(r["eligible"] for r in xs),gate_reasons=dict(collections.Counter(str(r["reason"]) for r in xs)),cost=dict(candidate_child_seconds=sum(r["cost"]["wall_seconds"] for r in xs),peak_individual_rss=max(r["cost"]["peak_rss"] for r in xs),stft_feature_only_seconds=sum(r["cost"]["stft_feature_only_seconds"] for r in xs),cqt_feature_beat_periodicity_seconds=sum(r["cost"]["cqt_feature_beat_periodicity_seconds"] for r in xs)),independent_accuracy="NOT_ASSESSED")
    return dict(format="audio-kg-r82-capability-feedback/1",status="LIMITED",first=group(first),representative=group([r for r in rows if r["section"]!=0]),adaptive_eligible_first=group([r for r in first if r["eligible"]]),first_ordinals=sorted(r["ordinal"] for r in first),acceptedClaims=0)
def persist(dest,rows,report):
    need(not dest.exists(),"fresh feedback destination")
    dest.mkdir(mode=0o700)
    db=sqlite3.connect(dest/"capability-evidence.sqlite")
    try:
        db.executescript("""
CREATE TABLE interval_evidence(ordinal INTEGER,section INTEGER,source_sha256 TEXT,rate INTEGER,frames INTEGER,eligible INTEGER,reason TEXT,evidence_sha256 TEXT,head TEXT,cost_json TEXT,PRIMARY KEY(ordinal,section));
CREATE TABLE capability_observation(ordinal INTEGER,section INTEGER,route TEXT,labeled_frames INTEGER,total_frames INTEGER,accuracy TEXT,PRIMARY KEY(ordinal,section,route),FOREIGN KEY(ordinal,section) REFERENCES interval_evidence);
CREATE TABLE combination_comparison(ordinal INTEGER,section INTEGER,pair TEXT,bucket TEXT,frames INTEGER,PRIMARY KEY(ordinal,section,pair,bucket),FOREIGN KEY(ordinal,section) REFERENCES interval_evidence);
""")
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            for r in rows:
                n,k=r["ordinal"],r["section"]
                db.execute("INSERT INTO interval_evidence VALUES(?,?,?,?,?,?,?,?,?,?)",(n,k,r["source_sha256"],r["rate"],r["frames"],r["eligible"],str(r["reason"]),r["evidence_sha256"],r["head"],json.dumps(r["cost"],sort_keys=True)))
                db.executemany("INSERT INTO capability_observation VALUES(?,?,?,?,?,?)",[(n,k,v,r["coverage"][v],r["frames"],"NOT_ASSESSED") for v in ROUTES])
                db.executemany("INSERT INTO combination_comparison VALUES(?,?,?,?,?)",[(n,k,p,b,x) for p,q in r["pairs"].items() for b,x in q.items()])
        need(db.execute("PRAGMA integrity_check").fetchone()==("ok",),"SQLite integrity")
        need(not db.execute("PRAGMA foreign_key_check").fetchall(),"SQLite foreign keys")
        counts=[db.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in ("interval_evidence","capability_observation","combination_comparison")]
        need(counts==[len(rows),3*len(rows),15*len(rows)],"SQLite readback")
        for v,x in db.execute("SELECT route,SUM(1.0*labeled_frames/rate)/SUM(1.0*total_frames/rate) FROM capability_observation JOIN interval_evidence USING(ordinal,section) WHERE section=0 GROUP BY route"):
            need(abs(x-report["first"]["coverage"][v])<1e-12,"SQLite metric readback")
    finally:db.close()
    report["sqlite_rows"]=counts
    raw=json.dumps(report,sort_keys=True,allow_nan=False,separators=(",",":")).encode()
    (dest/"feedback.json").write_bytes(raw)
    return dict(report_sha256=hashlib.sha256(raw).hexdigest(),sqlite_sha256=hashlib.sha256((dest/"capability-evidence.sqlite").read_bytes()).hexdigest(),**report)
class Tests(unittest.TestCase):
    def test_alignment(self):
        def r(a,b,v):return dict(start_frame=a,end_frame=b,label=v)
        a=[r(0,5,[0,"maj"]),r(5,10,None)]
        b=[r(0,2,[0,"maj"]),r(2,4,[1,"min"]),r(4,7,None),r(7,9,[2,"maj"]),r(9,10,None)]
        self.assertEqual(overlap(a,b,0,10),dict(both_agree=2,both_conflict=2,left_only=1,right_only=2,both_abstain=3))
    def test_gap(self):
        with self.assertRaises(ValueError):check_rows([dict(start_frame=1,end_frame=10,label=None)],0,10)
    def test_scope(self):
        self.assertEqual(scope(37),[(37,0),(38,0),(39,0),(40,0),(37,1),(37,2)])
        with self.assertRaises(ValueError):scope(61)
    def test_weight_and_db(self):
        def row(n,k,rate):
            return dict(ordinal=n,section=k,source_sha256=str(n),rate=rate,frames=20*rate,coverage={v:10*rate for v in ROUTES},pairs={x+"__"+y:dict(both_agree=10*rate,both_abstain=10*rate,left_only=0,right_only=0,both_conflict=0) for x,y in PAIRS},eligible=False,reason="fixed",cost=dict(wall_seconds=1,peak_rss=4,stft_feature_only_seconds=.1,cqt_feature_beat_periodicity_seconds=.5),evidence_sha256="x",head="h")
        rows=[row(21,0,44100),row(22,0,48000),row(21,1,44100)];o=aggregate(rows)
        self.assertEqual(o["first"]["coverage"]["fixed"],.5)
        self.assertEqual(o["first"]["pairs"]["fixed__stft"]["both_agree"],20)
        self.assertEqual(o["representative"]["intervals"],1)
        with tempfile.TemporaryDirectory() as d:self.assertEqual(persist(P(d)/"out",rows,o)["sqlite_rows"],[3,9,45])
        with self.assertRaises(ValueError):aggregate(rows+[rows[0]])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--test",action="store_true");p.add_argument("--run",nargs=3,action="append",metavar=("PATH","PIN","HEAD"));p.add_argument("--dest",type=P)
    a=p.parse_args()
    if a.test:unittest.main(argv=["test"],verbosity=2)
    else:
        need(a.run and a.dest,"run and fresh output required")
        rows=[]
        for path,pin,head in a.run:rows.extend(load(P(path),pin,head))
        print("CAPABILITY_FEEDBACK "+json.dumps(persist(a.dest,rows,aggregate(rows)),sort_keys=True,allow_nan=False),flush=True)
