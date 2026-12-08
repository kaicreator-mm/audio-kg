"""B3 source-bound matched capability evidence; no audio access or model execution."""
import argparse,collections,hashlib,json,math,pathlib,sqlite3,tempfile,unittest
from fractions import Fraction
from v02_capability_feedback import need,read,check_rows,overlap,BUCKETS
P=pathlib.Path
ROUTES=("raw_cqt","raw_stft","adaptive_cqt","hpss_cqt","hpss_stft")
STRUCT=("raw_cqt","raw_stft","hpss_cqt","hpss_stft")
PAIRS=(("raw_cqt","raw_stft"),("raw_cqt","adaptive_cqt"),("raw_cqt","hpss_cqt"),("raw_stft","hpss_stft"),("hpss_cqt","hpss_stft"))
STARTS=(41,45,49,53,57)
def tasks(start,partial=False):
    need(start in STARTS,"B3 wave")
    return [(n,0) for n in ([45,48] if partial and start==45 else range(start,start+4))]+[(start,1),(start,2)]
def structure(z,lo,hi):
    need(z["section_truth"]=="NOT_ASSESSED" and z["state"] in ("CANDIDATE","INSUFFICIENT_FEATURES"),"section truth/scope")
    blocks=z["blocks"];need(bool(blocks),"structure blocks")
    at=lo;spans=set()
    for q in blocks:
        a,b=q["interval"];need(type(a) is int and type(b) is int and a==at and a<b<=hi and type(q["usable"]) is bool,"block geometry")
        at=b;spans.add((a,b))
    need(at==hi,"structure interval end")
    boundaries=[q["frame"] for q in z["boundaries"]]
    need(len(set(boundaries))==len(boundaries) and all(q in {a for a,b in spans} and lo<q<hi for q in boundaries),"boundary geometry")
    pairs=[(tuple(q["a"]),tuple(q["b"])) for q in z["repetition_pairs"]]
    need(len(pairs)<=40 and len(set(pairs))==len(pairs) and all(a in spans and b in spans and a[1]<=b[0] for a,b in pairs),"repetition geometry")
    return dict(state=z["state"],blocks=len(blocks),usable_blocks=sum(q["usable"] for q in blocks),boundaries=sorted(boundaries),repetition_pairs=sorted(pairs))
def load_wave(d,head,start,bpin,cpin):
    need(d.name=="wave-"+str(start),"wave path")
    b=read(d/"batch-result.json",bpin);z=read(d/"candidate-tools/result.private.json",cpin)
    partial=start==45 and len(b["rows"])==2;ords=[45,48] if partial else list(range(start,start+4))
    need(b["actual_calls"]==2*len(ords) and len(b["rows"])==len(ords) and b["acceptedClaims"]==0,"native result")
    need(z["format"]=="audio-kg-r82-batch3-candidate/1" and z["head"]==head and z["batch_sha256"]==bpin and z["acceptedClaims"]==0 and z["independent_accuracy"]=="NOT_ASSESSED","candidate pin")
    need([(x["result"]["ordinal"],x["result"]["section"]) for x in z["rows"]]==tasks(start,partial),"exact tasks")
    return verify_rows(b,z,ords,head,cpin,cohort="B3")

def verify_rows(b,z,ords,head,cpin,*,cohort):
    need(cohort in ("B3","B4_ENGINEERING","E01_ENGINEERING","E02_ENGINEERING","E03_ENGINEERING","E04_ENGINEERING","E05_ENGINEERING","E06_ENGINEERING","E07_ENGINEERING"),"explicit cohort")
    out=[]
    for item in z["rows"]:
        r=item["result"];n,k=r["ordinal"],r["section"];base=b["rows"][ords.index(n)]
        need(r["source_sha256"]==base["source_sha256"] and r["clock"]==base["clock"] and r["original_seal_sha256"]==base["seal"]["seal_sha256"] and r["original_mix_terminal_sha256"]==base["terminal_sha256"][1],"lineage")
        rate,N,ch=(r["clock"][q] for q in ("sample_rate_hz","frame_count","source_channels"));L=20*rate;lo=(0,(N-L)//2,N-L)[k];hi=lo+L
        if cohort=="B3":
            expected=(22050,2) if n==41 else (44100,1) if n==51 else (48000,2) if n in (53,55) else (44100,2)
            geometry=(rate,ch)==expected and 41<=n<=60
        else:
            geometry=((61<=n<=80) if cohort=="B4_ENGINEERING" else (1<=n<=20)) and rate in (22050,44100,48000) and ch in (1,2) and N<=360*rate and N*ch*4<=128*1024**2
        need(geometry and N>=L and r["interval"]==[lo,hi] and r["baseline_exact"]==(k==0) and r["native_decodes"]==r["resample_calls"]==r["acceptedClaims"]==0 and r["independent_accuracy"]=="NOT_ASSESSED","B3 interval scope")
        candidates=r["candidate_rows"];need(set(candidates)==set(ROUTES),"candidate routes")
        for rr in candidates.values():check_rows(rr,lo,hi)
        cov={v:sum(q["end_frame"]-q["start_frame"] for q in rr if q["label"] is not None) for v,rr in candidates.items()}
        need(all(abs(cov[v]/L-r["coverage"][v])<1e-12 for v in ROUTES),"coverage readback")
        pairs={a+"__"+b:overlap(candidates[a],candidates[b],lo,hi) for a,b in PAIRS}
        need(pairs==r["comparison_native_frames"],"paired comparison readback")
        eligible=r["adaptive"]["eligible"];need(type(eligible) is bool,"adaptive gate")
        if not eligible:need(candidates["raw_cqt"]==candidates["adaptive_cqt"],"fallback drift")
        need(set(r["structure_candidates"])==set(STRUCT),"structure routes")
        structs={v:structure(s,lo,hi) for v,s in r["structure_candidates"].items()}
        cost=dict(r["seconds"],wall_seconds=item["observed"]["wall_seconds"],peak_rss=item["observed"]["wait4_peak_rss_bytes"])
        need(all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in cost.values()),"cost")
        out.append(dict(ordinal=n,section=k,source_sha256=r["source_sha256"],rate=rate,frames=L,coverage=cov,pairs=pairs,eligible=eligible,reason=r["adaptive"]["reason"],structures=structs,cost=cost,evidence_sha256=cpin,head=head))
    return out
def load(run,pin,head):
    z=read(run/"result.private.json",pin)
    need(z["format"]=="audio-kg-r82-dev-waves/1" and z["head"]==head and z["heldout_decodes"]==z["acceptedClaims"]==0,"terminal scope")
    actual=[w["ordinals"] for w in z["waves"]]
    resume=actual==[[45,48],[49,50,51,52],[53,54,55,56],[57,58,59,60]]
    need(resume or actual==[list(range(s,s+4)) for s in STARTS],"B3 cohort")
    if resume:need([x["ordinal"] for x in z["failed_sources"]]==[46,47],"failure denominator")
    out=[]
    for w in z["waves"]:
        s=w["ordinals"][0];need(w["candidate"]["calls"]==len(w["ordinals"])+2,"candidate count")
        out+=load_wave(run/("wave-"+str(s)),head,s,w["batch_sha256"],w["candidate"]["result_sha256"])
    return out
def aggregate(rows):
    need(rows and len({(r["ordinal"],r["section"]) for r in rows})==len(rows),"duplicate interval")
    first=[r for r in rows if r["section"]==0];need(len({r["source_sha256"] for r in first})==len(first),"duplicate source")
    def group(xs):
        if not xs:return None
        def sec(f):return float(sum(Fraction(f(r),r["rate"]) for r in xs))
        total=sec(lambda r:r["frames"])
        structs={v:dict(candidate_intervals=sum(r["structures"][v]["state"]=="CANDIDATE" for r in xs),boundaries=sum(len(r["structures"][v]["boundaries"]) for r in xs),repetition_pairs=sum(len(r["structures"][v]["repetition_pairs"]) for r in xs),usable_blocks=sum(r["structures"][v]["usable_blocks"] for r in xs),blocks=sum(r["structures"][v]["blocks"] for r in xs),reference="NOT_ASSESSED") for v in STRUCT}
        agreement={}
        for v in STRUCT[1:]:
            agreement[v]=dict(exact_boundary_matches=sum(len(set(r["structures"]["raw_cqt"]["boundaries"])&set(r["structures"][v]["boundaries"])) for r in xs),baseline_boundaries=structs["raw_cqt"]["boundaries"],candidate_boundaries=structs[v]["boundaries"],exact_repetition_matches=sum(len(set(r["structures"]["raw_cqt"]["repetition_pairs"])&set(r["structures"][v]["repetition_pairs"])) for r in xs),reference="NOT_ASSESSED")
        return dict(intervals=len(xs),seconds=total,coverage={v:sec(lambda r:r["coverage"][v])/total for v in ROUTES},pairs={a+"__"+b:{k:sec(lambda r:r["pairs"][a+"__"+b][k]) for k in BUCKETS} for a,b in PAIRS},eligible=sum(r["eligible"] for r in xs),gate_reasons=dict(collections.Counter(r["reason"] for r in xs)),structures=structs,structure_agreement=agreement,cost={k:(max(r["cost"][k] for r in xs) if k=="peak_rss" else sum(r["cost"][k] for r in xs)) for k in xs[0]["cost"]},independent_accuracy="NOT_ASSESSED")
    return dict(format="audio-kg-r82-b3-capability-feedback/1",status="LIMITED",first=group(first),representative=group([r for r in rows if r["section"]!=0]),eligible_first=group([r for r in first if r["eligible"]]),first_ordinals=sorted(r["ordinal"] for r in first),acceptedClaims=0)
def persist(dest,rows,report):
    need(not dest.exists(),"fresh evidence destination");dest.mkdir(mode=0o700)
    db=sqlite3.connect(dest/"capability-evidence.sqlite")
    try:
        db.executescript("""
PRAGMA foreign_keys=ON;
CREATE TABLE interval_evidence(ordinal INTEGER,section INTEGER,rate INTEGER,frames INTEGER,source_sha256 TEXT,evidence_sha256 TEXT,head TEXT,eligible INTEGER,reason TEXT,cost_json TEXT,PRIMARY KEY(ordinal,section));
CREATE TABLE harmony_observation(ordinal INTEGER,section INTEGER,route TEXT,labeled_frames INTEGER,PRIMARY KEY(ordinal,section,route),FOREIGN KEY(ordinal,section) REFERENCES interval_evidence);
CREATE TABLE comparison(ordinal INTEGER,section INTEGER,pair TEXT,bucket TEXT,frames INTEGER,PRIMARY KEY(ordinal,section,pair,bucket),FOREIGN KEY(ordinal,section) REFERENCES interval_evidence);
CREATE TABLE structure_observation(ordinal INTEGER,section INTEGER,route TEXT,result_json TEXT,PRIMARY KEY(ordinal,section,route),FOREIGN KEY(ordinal,section) REFERENCES interval_evidence);
""")
        with db:
            for r in rows:
                n,k=r["ordinal"],r["section"]
                db.execute("INSERT INTO interval_evidence VALUES(?,?,?,?,?,?,?,?,?,?)",(n,k,r["rate"],r["frames"],r["source_sha256"],r["evidence_sha256"],r["head"],r["eligible"],r["reason"],json.dumps(r["cost"],sort_keys=True)))
                db.executemany("INSERT INTO harmony_observation VALUES(?,?,?,?)",[(n,k,v,r["coverage"][v]) for v in ROUTES])
                db.executemany("INSERT INTO comparison VALUES(?,?,?,?,?)",[(n,k,p,b,x) for p,q in r["pairs"].items() for b,x in q.items()])
                db.executemany("INSERT INTO structure_observation VALUES(?,?,?,?)",[(n,k,v,json.dumps(r["structures"][v],sort_keys=True)) for v in STRUCT])
        need(db.execute("PRAGMA integrity_check").fetchone()==("ok",) and not db.execute("PRAGMA foreign_key_check").fetchall(),"SQLite integrity")
        counts=[db.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in ("interval_evidence","harmony_observation","comparison","structure_observation")]
        need(counts==[len(rows),5*len(rows),25*len(rows),4*len(rows)],"SQLite rows")
        for v,x in db.execute("SELECT route,SUM(1.0*labeled_frames/rate)/SUM(1.0*frames/rate) FROM harmony_observation JOIN interval_evidence USING(ordinal,section) WHERE section=0 GROUP BY route"):
            need(abs(x-report["first"]["coverage"][v])<1e-12,"SQLite metric readback")
    finally:db.close()
    report["sqlite_rows"]=counts
    raw=json.dumps(report,sort_keys=True,allow_nan=False,separators=(",",":")).encode();(dest/"feedback.json").write_bytes(raw)
    return dict(report_sha256=hashlib.sha256(raw).hexdigest(),sqlite_sha256=hashlib.sha256((dest/"capability-evidence.sqlite").read_bytes()).hexdigest(),**report)
class Tests(unittest.TestCase):
    def test_structure(self):
        z=dict(section_truth="NOT_ASSESSED",state="CANDIDATE",blocks=[dict(interval=[0,5],usable=True),dict(interval=[5,10],usable=True)],boundaries=[dict(frame=5)],repetition_pairs=[])
        self.assertEqual(structure(z,0,10)["boundaries"],[5])
        z["boundaries"]=[dict(frame=4)]
        with self.assertRaises(ValueError):structure(z,0,10)
    def test_scope(self):
        self.assertEqual(tasks(57),[(57,0),(58,0),(59,0),(60,0),(57,1),(57,2)])
        with self.assertRaises(ValueError):tasks(61)
    def test_aggregate_db(self):
        def row(n,k,rate):
            s=dict(state="CANDIDATE",blocks=2,usable_blocks=2,boundaries=[rate],repetition_pairs=[])
            return dict(ordinal=n,section=k,rate=rate,frames=20*rate,source_sha256=str(n),evidence_sha256="x",head="h",eligible=False,reason="fixed",cost=dict(wall_seconds=1,peak_rss=5),coverage={v:10*rate for v in ROUTES},pairs={a+"__"+b:dict(both_abstain=10*rate,both_agree=10*rate,left_only=0,right_only=0,both_conflict=0) for a,b in PAIRS},structures={v:s for v in STRUCT})
        rows=[row(41,0,22050),row(42,0,44100),row(41,1,22050)]
        q=aggregate(rows);self.assertEqual(q["first"]["coverage"]["hpss_cqt"],.5);self.assertEqual(q["first"]["structures"]["raw_cqt"]["boundaries"],2)
        with tempfile.TemporaryDirectory() as d:self.assertEqual(persist(P(d)/"out",rows,q)["sqlite_rows"],[3,15,75,12])
        with self.assertRaises(ValueError):aggregate(rows+[rows[0]])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--test",action="store_true");p.add_argument("--run",nargs=3);p.add_argument("--wave",nargs=5,action="append");p.add_argument("--dest",type=P);a=p.parse_args()
    if a.test:unittest.main(argv=["test"],verbosity=2)
    else:
        need((a.run or a.wave) and a.dest,"pinned input")
        rows=load(P(a.run[0]),a.run[1],a.run[2]) if a.run else []
        for wave in a.wave or []:rows+=load_wave(P(wave[0]),wave[1],int(wave[2]),wave[3],wave[4])
        print("B3_FEEDBACK "+json.dumps(persist(a.dest,rows,aggregate(rows)),sort_keys=True,allow_nan=False),flush=True)
