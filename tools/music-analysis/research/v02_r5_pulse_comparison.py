"""E01 R5 paired pulse-grid experiment and source-linked successor knowledge.
Requires actual baseline consumption receipt. No original decode or resample.
"""
import pathlib,sys,json,time,os,fcntl,shutil,sqlite3,collections,unittest
import sap
import v02_local_intake as i
import v02_exposure_control as e
import v02_e01_engineering as engine
import v02_e01_feedback_consume as feedback
import v02_r1_retained as retained
import v02_rhythm_evidence as rhythm
import v02_beat_reference_score as events
import r5_pulse_grid as pulse
from song_assets.pipeline_v2_local_process import Limits,run_json
P=pathlib.Path
ROOT="v02-e01-engineering-244-f91625eb"
BASE_HEAD="55d079d7b635d987b76ccba2de07ce332d78accf"
TASKS=[(n,0) for n in range(1,21)]+[(n,k) for n in (1,5,9,13,17) for k in (1,2)]
need=i.need
def compare(base,alt,lo,hi,rate):
    a=events.events(base,lo,hi);b=events.events(alt,lo,hi)
    m=events.match(a,b,rate)
    # Symmetric agreement, neither route is reference truth.
    return dict(baseline_events=len(a),candidate_events=len(b),matched_events=m,baseline_only=len(a)-m,candidate_only=len(b)-m,event_agreement=2*m/(len(a)+len(b)) if a or b else None,interpretation="PAIR_AGREEMENT_NOT_ACCURACY")
def worker(w,n,k):
    need((n,k) in TASKS,"exact task")
    z=e.load_pinned(w/ROOT/"result.private.json",feedback.PIN)
    need(z["head"]==feedback.HEAD and z["membership_sha256"]==engine.PIN and z["final_access"]==z["acceptedClaims"]==0,"exact E01")
    ids=engine.membership(w);h=ids[n-1];wave=next(v for v in z["waves"] if n in v["valid"]);d=w/ROOT/("wave-"+str(wave["start"]))
    b=e.load_pinned(d/"batch-result.json",wave["batch_sha256"]);q=e.load_pinned(d/"candidate-tools/result.private.json",wave["candidate_sha256"])
    old=next(x["result"] for x in q["rows"] if (x["result"]["ordinal"],x["result"]["section"])==(n,k))
    r,_,x,mp=retained.load_member(w,k,d,b,h)
    lo,hi=retained.bound(r["clock"],k);rate=r["clock"]["sample_rate_hz"]
    need(old["source_sha256"]==r["source_sha256"]==h and old["clock"]==r["clock"] and old["interval"]==[lo,hi] and old["original_seal_sha256"]==r["seal"]["seal_sha256"] and old["original_mix_terminal_sha256"]==r["terminal_sha256"][1],"retained anchor")
    t=time.monotonic();v=pulse.observe(x,pulse.RATE);component=time.monotonic()-t
    grid=sorted(set(min(hi-1,max(lo,sap.mapped(mp["target_start_frame"]+p,pulse.RATE,rate))) for p in v["grid"]))
    v["grid"]=grid
    a,g=rhythm.verify_interval(old,dict(rate=rate,ordinal=n,section=k),wave["candidate_sha256"])
    return dict(ordinal=n,section=k,source_sha256=h,clock=r["clock"],interval=[lo,hi],seal_sha256=r["seal"]["seal_sha256"],prior_candidate_sha256=wave["candidate_sha256"],baseline=a,candidate=v,comparison=compare(a["beats"],grid,lo,hi,rate),candidate_component_seconds=component,baseline_composite_seconds=old["seconds"]["raw_cqt_beat_periodicity"],native_decodes=0,resample_calls=0,acceptedClaims=0,independent_accuracy="NOT_ASSESSED")
def successor(body,rows):
    # Do not promote a candidate. Keep baseline evidence and append pair comparison.
    v=json.loads(json.dumps(body));d=v["dimensions"]["rhythm"]
    need(d["state"]=="CANDIDATE_TECHNICAL","baseline rhythm consumption")
    for a in rows:
        c=a["candidate"];p=a["comparison"]
        ref=dict(table="pulse_comparison",ordinal=a["ordinal"],section=a["section"],receipt_sha256=a["prior_candidate_sha256"],candidate_attempt_sha256=a["attempt_sha256"])
        d["findings"].append(dict(state="CANDIDATE_TECHNICAL",interval=a["interval"],evidence=ref,observation=dict(candidate_state=c["state"],candidate_reason=c["reason"],periodicity_candidates=c["candidates"],comparison=p),limits="two distinct candidate routes; agreement is not musical correctness or meter"))
        v["conditional_actions"].append(dict(kind="COMPARE_PULSE_ROUTES",state="CONDITIONAL_NOT_QUALIFIED",evidence=ref,interval=a["interval"],instruction="Compare the two pulse candidates by listening before selecting a grid; preserve uncertainty when either route abstains or disagrees."))
    return v
def run(w,base,base_pin,dest,head):
    need(dest.parent.resolve()==w.resolve() and not dest.exists() and base.parent.resolve()==w.resolve(),"fresh source-local output")
    z=e.load_pinned(base/"result.private.json",base_pin)
    need(z["head"]==BASE_HEAD and z["source_receipt"]==feedback.PIN and z["valid"]==20 and z["batch"]=="E01" and z["final_access"]==z["acceptedClaims"]==z["new_audio_calls"]==0 and z["rhythm"]["intervals"]==30,"actual baseline feedback")
    dbp=base/"song-evidence.sqlite";ap=base/"analysis.sqlite"
    need(sap.file_sha(dbp)==z["sqlite_sha256"] and sap.file_sha(ap)==z["analysis_sqlite_sha256"],"baseline assets")
    lock=P(sap.read_json(w/"config-7f8ca05.json")["locks"]["akg_manual"]);need(lock.is_file() and not lock.is_symlink(),"manual lock")
    with lock.open("rb") as lf:
        fcntl.flock(lf,fcntl.LOCK_EX|fcntl.LOCK_NB)
        mem=int(next(x.split()[1] for x in P("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")))*1024
        need(mem>=6*1024**3 and shutil.disk_usage(w).free>=1024**3,"resources")
        dest.mkdir(mode=0o700);rows=[]
        db=sqlite3.connect(dbp.resolve().as_uri()+"?mode=ro",uri=True);old=sqlite3.connect(ap.resolve().as_uri()+"?mode=ro",uri=True)
        out=sqlite3.connect(dest/"comparison.sqlite")
        try:
            for conn in (db,old):need(conn.execute("PRAGMA integrity_check").fetchone()==("ok",),"baseline integrity")
            out.executescript("PRAGMA foreign_keys=ON; CREATE TABLE analysis(ordinal INTEGER PRIMARY KEY,source_sha256 TEXT UNIQUE NOT NULL,body TEXT NOT NULL); CREATE TABLE pulse_comparison(ordinal INTEGER,section INTEGER,body TEXT NOT NULL,PRIMARY KEY(ordinal,section),FOREIGN KEY(ordinal) REFERENCES analysis);")
            for n,k in TASKS:
                o=run_json([sys.executable,str(P(__file__).resolve()),"worker",str(w),str(n),str(k)],cwd=P(__file__).resolve().parents[3],env=dict(os.environ,CUDA_VISIBLE_DEVICES="",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1"),limits=Limits(60,4*1024**3,262144,262144))
                pin=i.write_private(dest/("attempt-%02d-%d.json"%(n,k)),o);need(o["status"]=="DONE","candidate worker")
                a=o["payload"];need((a["ordinal"],a["section"])==(n,k) and a["native_decodes"]==a["resample_calls"]==a["acceptedClaims"]==0,"actual task")
                rr=db.execute("SELECT r.body,s.source_sha256,s.seal_sha256,s.clock_json FROM rhythm r JOIN song s USING(ordinal) WHERE r.ordinal=? AND r.section=?",(n,k)).fetchone()
                need(rr is not None and json.loads(rr[0])==a["baseline"] and rr[1]==a["source_sha256"] and rr[2]==a["seal_sha256"] and json.loads(rr[3])==a["clock"],"baseline rhythm parity")
                a.update(attempt_sha256=pin,wall_seconds=o["wall_seconds"],peak_rss=o["wait4_peak_rss_bytes"]);rows.append(a)
                print("R5_PULSE_DONE",n,k,a["candidate"]["state"],flush=True)
            stats=[]
            with out:
                for n in range(1,21):
                    q=old.execute("SELECT source_sha256,body FROM analysis WHERE ordinal=?",(n,)).fetchone();need(q is not None,"baseline song")
                    rs=[a for a in rows if a["ordinal"]==n];need(all(a["source_sha256"]==q[0] for a in rs),"successor identity")
                    v=successor(json.loads(q[1]),rs);out.execute("INSERT INTO analysis VALUES(?,?,?)",(n,q[0],json.dumps(v,sort_keys=True,ensure_ascii=False,allow_nan=False)))
                    for a in rs:out.execute("INSERT INTO pulse_comparison VALUES(?,?,?)",(n,a["section"],json.dumps(a,sort_keys=True,allow_nan=False)))
                    need(json.loads(out.execute("SELECT body FROM analysis WHERE ordinal=?",(n,)).fetchone()[0])==v,"successor readback")
                    md=dest/f"E01-{n:02d}.md";md.write_text("# Rhythm comparison — candidate evidence only\n\n"+"\n\n".join("## "+d+"\n"+json.dumps(x,ensure_ascii=False,sort_keys=True) for d,x in v["dimensions"].items())+"\n\n## Conditional arrangement preparation\n"+json.dumps(v["conditional_actions"],ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8");md.chmod(0o600)
                    stats.append(dict(ordinal=n,added_findings=len(rs),added_conditional_actions=len(rs),markdown_sha256=sap.file_sha(md)))
            need(out.execute("PRAGMA integrity_check").fetchone()==("ok",) and not out.execute("PRAGMA foreign_key_check").fetchall() and out.execute("SELECT count(*) FROM pulse_comparison").fetchone()==(30,),"comparison integrity")
        finally:out.close();old.close();db.close()
        need(sap.file_sha(dbp)==z["sqlite_sha256"] and sap.file_sha(ap)==z["analysis_sqlite_sha256"] and sap.file_sha(base/"result.private.json")==base_pin,"baseline unchanged")
        (dest/"comparison.sqlite").chmod(0o600)
        public=[dict(ordinal=a["ordinal"],section=a["section"],state=a["candidate"]["state"],reason=a["candidate"]["reason"],baseline_reason=a["baseline"]["reason"],comparison=a["comparison"],candidate_component_seconds=a["candidate_component_seconds"],baseline_composite_seconds=a["baseline_composite_seconds"],wall_seconds=a["wall_seconds"],peak_rss=a["peak_rss"],attempt_sha256=a["attempt_sha256"]) for a in rows]
        result=dict(format="audio-kg-r82-e01-r5-pulse-comparison/1",head=head,source_receipt=feedback.PIN,baseline_receipt=base_pin,planned=20,valid=20,intervals=30,rows=public,technical=stats,sqlite_sha256=sap.file_sha(dest/"comparison.sqlite"),independent_accuracy="NOT_ASSESSED",adoption="PENDING_EVIDENCE_DECISION",new_source_decodes=0,new_resamples=0,final_access=0,acceptedClaims=0)
        pin=i.write_private(dest/"result.private.json",result);print("R5_PULSE_RESULT "+json.dumps(dict(result_sha256=pin,**result),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_agreement(self):
        self.assertEqual(compare([100,200],[107,208],0,300,100)["matched_events"],1)
        self.assertIsNone(compare([],[],0,300,100)["event_agreement"])
    def test_successor(self):
        body=dict(dimensions=dict(rhythm=dict(state="CANDIDATE_TECHNICAL",findings=[])),conditional_actions=[])
        a=dict(ordinal=1,section=0,interval=[0,20],candidate=dict(state="ABSTAIN",reason="WEAK_PERIODICITY",candidates=[]),comparison={},prior_candidate_sha256="p",attempt_sha256="a")
        v=successor(body,[a]);self.assertEqual(len(v["dimensions"]["rhythm"]["findings"]),1);self.assertEqual(body["dimensions"]["rhythm"]["findings"],[])
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    elif sys.argv[1]=="worker":print(json.dumps(worker(P(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4])),sort_keys=True,allow_nan=False))
    else:run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3],P(sys.argv[4]),sys.argv[5])
