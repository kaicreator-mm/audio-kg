"""R4 actual B4 retained paired revalidation, no new decode/resample."""
import pathlib,sys,json,time,os,fcntl,shutil,sqlite3,collections,unittest
import numpy as np
import librosa
import sap
import v02_local_intake as i
import v02_exposure_control as e
import v02_b4_feedback_consume as previous
import v02_r1_retained as retained
import v02_tool_comparison as stft
import v02_r2_hpss as hpss
import v02_r4_gap_policy as policy
import v02_technical_analysis as analysis
from v02_cost_policy import RAW,ALL,compare
from v02_candidate_fusion import fuse,need
from music_algorithms import channel,features,harmony
from song_assets.pipeline_v2_local_process import Limits,run_json
P=pathlib.Path;RATE=22050
ENGINE="959a709faaccebfdd427d2276f79e91d186cf3fc42fdd932af9fd83bf549b04c"
FEEDBACK="59a24fcce666b87084aa3c99532f2b799f5ac60e035ff0de1c8ae57d0ab09352"
SQLITE="47f47922c047b6c22eeebd6c1310e45ac6f99bd53adbab894e5930958f300a70"
ROOT="v02-b4-engineering-244-92a34487"
FEEDROOT="v02-b4-feedback-consumption-244-2a627f36"
def observe(x,mp,clock,section,expected):
    """Execute actual raw DSP then gate the supplemental DSP."""
    mono,projection=channel.mean_mono(x);need(len(mono)==20*RATE and (projection["retained_energy_ratio"] is None or projection["retained_energy_ratio"]>=.1),"exact PCM scope")
    lo,hi=retained.bound(clock,section);R=clock["sample_rate_hz"]
    def back(v):return lo if v==0 else hi if v==len(mono) else min(hi,max(lo,sap.mapped(mp["target_start_frame"]+v,RATE,R)))
    windows=list(zip(range(0,len(mono),2*RATE),list(range(2*RATE,len(mono),2*RATE))+[len(mono)]))
    def rows(f,hop):return [dict(start_frame=back(a),end_frame=back(b),label=None if z is None else list(z)) for a,b,z in harmony.predict_chords(f,windows,hop)]
    t=time.monotonic();c,_,hop=features.observe(mono,RATE);s=stft.stft_chroma(mono);raw=dict(raw_cqt=rows(c,hop),raw_stft=rows(s,hop));raw_sec=time.monotonic()-t
    need(all(raw[k]==expected[k] for k in RAW),"actual raw exact")
    times=[]
    def enhance():
        t=time.monotonic();h,_=hpss.split(mono);hc=np.zeros((12,1+len(h)//512)) if np.sqrt(np.mean(h*h))<1e-5 else librosa.feature.chroma_cqt(y=h,sr=RATE,hop_length=512);hs=stft.stft_chroma(h)
        y=dict(hpss_cqt=rows(hc,hop),hpss_stft=rows(hs,hop));times.append(time.monotonic()-t);need(all(y[k]==expected[k] for k in y),"actual HPSS exact");return y
    t=time.monotonic();z=policy.execute(raw,lo,hi,enhance);conditional_sec=time.monotonic()-t
    old=compare({k:expected[k] for k in ALL},lo,hi,selected=z["selected"])
    need(z["rows"]==policy.semantic(old["rows"]) and z["candidate_frames"]==old["guarded_candidate_frames"] and len(times)==int(z["selected"]),"exact policy output")
    # Only the two no-gap intervals get an additional unconditional control.
    control=None
    if not z["selected"]:
        enhance();control=times[-1]
    return dict(selected=z["selected"],candidate_frames=z["candidate_frames"],raw_gap_frames=z["raw_gap_frames"],rows=z["rows"],raw_seconds=raw_sec,conditional_seconds=conditional_sec,actual_hpss_seconds=times[0] if z["selected"] else 0.,extra_unconditional_control_seconds=control,conditional_hpss_calls=int(z["selected"]),control_hpss_calls=int(control is not None),independent_accuracy="NOT_ASSESSED",native_decodes=0,resample_calls=0,acceptedClaims=0)
def worker(w,n,k):
    root=w/ROOT;z=e.load_pinned(root/"result.private.json",ENGINE);ns,_=previous.terminal(z);need(n in ns and k in (0,1,2),"B4 exact member")
    wave=next(v for v in z["waves"] if n in v["valid"]);d=root/("wave-"+str(wave["start"]))
    b=e.load_pinned(d/"batch-result.json",wave["batch_sha256"]);cand=e.load_pinned(d/"candidate-tools/result.private.json",wave["candidate_sha256"])
    part=e.load_pinned(w/"v02-b0-clock-244-951b6e2f/partition-candidate.private.json",previous.PART);h=part["iteration_candidate"][n-61]
    old=next(x["result"] for x in cand["rows"] if (x["result"]["ordinal"],x["result"]["section"])==(n,k))
    r,_,x,mp=retained.load_member(w,k,d,b,h)
    need(old["source_sha256"]==r["source_sha256"]==h and old["clock"]==r["clock"] and old["original_seal_sha256"]==r["seal"]["seal_sha256"] and old["original_mix_terminal_sha256"]==r["terminal_sha256"][1],"retained lineage")
    q=observe(x,mp,r["clock"],k,old["candidate_rows"])
    return dict(ordinal=n,section=k,source_sha256=h,clock=r["clock"],prior_candidate_sha256=wave["candidate_sha256"],**q)
def run(w,dest,head):
    need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh result")
    root=w/ROOT;z,members,obs,items,_=previous.load(w,root,ENGINE)
    prior=w/FEEDROOT;f=prior/"song-evidence.sqlite";r=prior/"result.private.json"
    receipt=e.load_pinned(r,FEEDBACK);need(receipt["source_receipt"]==ENGINE and receipt["valid"]==20 and receipt["final_access"]==receipt["acceptedClaims"]==0 and sap.file_sha(f)==receipt["sqlite_sha256"]==SQLITE,"exact prior consumer")
    need(len(items)==30 and len(members)==20,"fixed 20/30")
    lock=P(sap.read_json(w/"config-7f8ca05.json")["locks"]["akg_manual"]);need(lock.is_file() and not lock.is_symlink(),"manual lock")
    with lock.open("rb") as lf:
        fcntl.flock(lf,fcntl.LOCK_EX|fcntl.LOCK_NB)
        mem=int(next(x.split()[1] for x in P("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")))*1024
        need(mem>=6*1024**3 and shutil.disk_usage(w).free>=1024**3,"resources")
        dest.mkdir(mode=0o700);rows=[]
        for item in items:
            n,k=item["key"];o=run_json([sys.executable,str(P(__file__).resolve()),"worker",str(w),str(n),str(k)],cwd=P(__file__).resolve().parents[3],env=dict(os.environ,CUDA_VISIBLE_DEVICES="",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1"),limits=Limits(80,4*1024**3,262144,262144))
            i.write_private(dest/("attempt-%02d-%d.json"%(n,k)),o);need(o["status"]=="DONE","actual worker")
            a=o["payload"];need(a["ordinal"]==n and a["section"]==k and a["source_sha256"]==item["source"] and a["native_decodes"]==a["resample_calls"]==a["acceptedClaims"]==0,"actual scope")
            rows.append(dict(result=a,observed={k:o[k] for k in ("wall_seconds","wait4_peak_rss_bytes")}))
            print("R4_GAP_DONE",n,k,a["selected"],flush=True)
        need(sum(q["result"]["conditional_hpss_calls"] for q in rows)==28 and sum(q["result"]["control_hpss_calls"] for q in rows)==2,"exact B4 call counts")
        db=sqlite3.connect(f.resolve().as_uri()+"?mode=ro",uri=True)
        out=sqlite3.connect(dest/"analysis.sqlite")
        stats=[]
        try:
            need(db.execute("PRAGMA integrity_check").fetchone()==("ok",),"prior SQLite")
            for q in rows:
                a=q["result"];b=db.execute("SELECT rows_json FROM harmony WHERE ordinal=? AND section=? AND route='gap_all'",(a["ordinal"],a["section"])).fetchone()
                need(b is not None and policy.semantic(json.loads(b[0]))==a["rows"],"consumer route exact")
            out.execute("CREATE TABLE analysis(ordinal INTEGER PRIMARY KEY,source_sha256 TEXT UNIQUE NOT NULL,body TEXT NOT NULL)")
            with out:
                for n in sorted(members):
                    v=analysis.project(db,n,route="gap_all")
                    out.execute("INSERT INTO analysis VALUES(?,?,?)",(n,v["anchor"]["source_sha256"],analysis.encode(v).decode()))
                    md=dest/f"D{n}.md";md.write_text("# Song %d — gap-only technical candidates\n\nIndependent accuracy NOT_ASSESSED; professional review MISSING.\n\n"%n+"\n\n".join("## "+d+"\n"+json.dumps(x,ensure_ascii=False,sort_keys=True) for d,x in v["dimensions"].items())+"\n\n## Conditional arrangement preparation\n"+json.dumps(v["conditional_actions"],ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8");md.chmod(0o600)
                    need(json.loads(out.execute("SELECT body FROM analysis WHERE ordinal=?",(n,)).fetchone()[0])==v,"consumer readback")
                    stats.append(dict(ordinal=n,findings=sum(len(d["findings"]) for d in v["dimensions"].values()),dimensions=sum(d["state"]!="MISSING" for d in v["dimensions"].values()),conditional_actions=len(v["conditional_actions"]),markdown_sha256=sap.file_sha(md)))
            need(out.execute("PRAGMA integrity_check").fetchone()==("ok",),"successor SQLite")
        finally:out.close();db.close()
        need(sap.file_sha(f)==SQLITE and sap.file_sha(r)==FEEDBACK and sap.file_sha(root/"result.private.json")==ENGINE,"unchanged inputs")
        path=dest/"analysis.sqlite";path.chmod(0o600)
        obj=dict(format="audio-kg-r82-r4-gap-execution/1",head=head,source_receipt=ENGINE,feedback_receipt=FEEDBACK,rows=rows,technical=stats,sqlite_sha256=sap.file_sha(path),actual_intervals=30,conditional_hpss_calls=28,extra_control_hpss_calls=2,independent_accuracy="NOT_ASSESSED",professional_review="MISSING",acceptedClaims=0,final_access=0,new_source_decodes=0,new_resamples=0)
        pin=i.write_private(dest/"result.private.json",obj)
        # Redact full musical candidates and source hashes.
        public=[{k:v for k,v in q["result"].items() if k not in ("rows","source_sha256","clock")} | q["observed"] for q in rows]
        print("R4_RESULT "+json.dumps(dict(result_sha256=pin,head=head,rows=public,technical=stats,sqlite_sha256=obj["sqlite_sha256"],actual_intervals=30,conditional_hpss_calls=28,extra_control_hpss_calls=2,independent_accuracy="NOT_ASSESSED",acceptedClaims=0,final_access=0,new_source_decodes=0,new_resamples=0),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_no_gap(self):
        r=[dict(start_frame=0,end_frame=20,label=[0,"maj"])]
        z=policy.execute(dict(raw_cqt=r,raw_stft=r),0,20,lambda: self.fail("unnecessary HPSS"))
        self.assertFalse(z["selected"]);self.assertEqual(z["candidate_frames"],20)
    def test_gap_and_conflict(self):
        def rr(a,b,c):return [dict(start_frame=0,end_frame=10,label=a),dict(start_frame=10,end_frame=20,label=b),dict(start_frame=20,end_frame=30,label=c)]
        raw=dict(raw_cqt=rr(None,[0,"maj"],[0,"maj"]),raw_stft=rr(None,[1,"maj"],None))
        enh=dict(hpss_cqt=rr([2,"maj"],[0,"maj"],[1,"maj"]),hpss_stft=rr([2,"maj"],[0,"maj"],[1,"maj"]))
        calls=[];z=policy.execute(raw,0,30,lambda:(calls.append(1) or enh))
        self.assertEqual(calls,[1]);self.assertEqual([x["state"] for x in z["rows"]],["CROSS_FAMILY_AGREEMENT","CONFLICT","SINGLE_FAMILY_CANDIDATE"]);self.assertEqual(z["candidate_frames"],20)
    def test_semantic(self):
        r=[dict(start_frame=a,end_frame=b,state="ABSTAIN",label=None) for a,b in ((0,5),(5,10))]
        self.assertEqual(policy.semantic(r),[dict(start_frame=0,end_frame=10,state="ABSTAIN",label=None)])
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    elif sys.argv[1]=="worker":print(json.dumps(worker(P(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4])),sort_keys=True,allow_nan=False))
    else:run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3])
