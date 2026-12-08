"""B4 matched tool evaluation + song knowledge consumer; read-only retained assets."""
import pathlib,sys,json,sqlite3,collections,time,unittest
from fractions import Fraction
import sap
import v02_exposure_control as e
import v02_local_intake as i
import v02_batch3_feedback as fb
import v02_policy_reference_bridge as bridge
import v02_dev_corpus_consumer as corpus
import v02_song_evidence_view as view
import v02_technical_analysis as analysis
import k02_corpus_consume as k
import k02_library as lib
P=pathlib.Path
HEAD="92a34487dc1e4b6bc1d89e6e5b76ca085e3548cf"
PART="ac225b689df822f5cb5a63c2ebdab9953f6c185dcad919d6d5b7a4502d21ba68"
STARTS=(61,65,69,73,77)
need=sap.need
def terminal(z):
    need(z["format"]=="audio-kg-r82-b4-engineering/1" and z["head"]==HEAD and z["partition_sha256"]==PART and z["scope"]=="ENGINEERING_FEEDBACK_ONLY" and z["planned"]==20 and z["final_access"]==z["acceptedClaims"]==0 and z["independent_accuracy"]=="NOT_ASSESSED","terminal scope")
    return terminal_members(z,STARTS)

def terminal_members(z,starts):
    first=starts[0]
    need(tuple(w["start"] for w in z["waves"])==starts,"wave order")
    ns=[n for w in z["waves"] for n in w["valid"]];fail=[r["ordinal"] for r in z["failures"]]
    need(len(ns)==len(set(ns)) and len(fail)==len(set(fail)) and not set(ns)&set(fail) and set(ns+fail)==set(range(first,first+20)),"terminal denominator")
    for w in z["waves"]:
        s=w["start"];v=w["valid"];need(v==sorted(v) and all(s<=n<s+4 for n in v) and w["actual_calls"]==2*len(v) and w["candidate_calls"]==len(v)+2*int(s in v),"wave counts")
    need(z["native_calls"]==2*len(ns) and z["candidate_calls"]==sum(w["candidate_calls"] for w in z["waves"]),"terminal calls")
    return ns,fail
def load(w,root,pin):
    part=e.load_pinned(w/"v02-b0-clock-244-951b6e2f/partition-candidate.private.json",PART)
    selected=part["iteration_candidate"];need(len(part["dev"])==60 and len(selected)==len(part["locked_final_candidate"])==20 and len(set(part["dev"]+selected+part["locked_final_candidate"]))==100,"partition")
    z=e.load_pinned(root/"result.private.json",pin);ns,failed=terminal(z)
    return load_members(root,z,selected,ns,head=HEAD,cohort="B4_ENGINEERING",first=61,batch_id="b4",prior_clocks=4)

def load_members(root,z,selected,ns,*,head,cohort,first,batch_id,prior_clocks):
    members={};observed=[];items=[];native_seconds=0.;native_peak=0;source_seconds=0.;rhythm=[];gap=[];pitch=[];whole=[];production=[];tonal=[];timbre=[]
    for wv in z["waves"]:
        s=wv["start"];ords=wv["valid"]
        if not ords:continue
        d=root/("wave-"+str(s));bp,cp=wv["batch_sha256"],wv["candidate_sha256"]
        b=e.load_pinned(d/"batch-result.json",bp);cand=e.load_pinned(d/"candidate-tools/result.private.json",cp)
        need(b["scope"]=="R82_"+batch_id.upper()+"_ENGINEERING_BASELINE_ACTUAL" and b["actual_calls"]==2*len(ords) and b["acceptedClaims"]==b["gpu_calls"]==b["provider_calls"]==b["asr_calls"]==0 and b["cache_reopen_hits"]==2*len(ords),"native receipt")
        need([r["source_sha256"] for r in b["rows"]]==[selected[n-first] for n in ords],"source membership")
        need(cand["format"]=="audio-kg-r82-"+batch_id+"-candidate/1" and cand["head"]==head and cand["batch_sha256"]==bp and cand["acceptedClaims"]==0 and cand["independent_accuracy"]=="NOT_ASSESSED","candidate receipt")
        tasks=[(n,0) for n in ords]+([(s,1),(s,2)] if s in ords else [])
        need([(q["result"]["ordinal"],q["result"]["section"]) for q in cand["rows"]]==tasks,"exact candidate tasks")
        rows=fb.verify_rows(b,cand,ords,head,cp,cohort=cohort);observed+=rows
        for v,item in zip(rows,cand["rows"]):
            r=item["result"];items.append(dict(key=[v["ordinal"],v["section"]],source=v["source_sha256"],rate=v["rate"],lo=r["interval"][0],hi=r["interval"][1],routes={key:r["candidate_rows"][key] for key in bridge.BASE}))
            if batch_id in ("e01","e02","e03","e04","e05","e06","e07"):
                from v02_rhythm_evidence import verify_interval
                rr,gg=verify_interval(r,v,cp);rhythm.append(rr);gap.append(gg)
            if batch_id in ("e02","e03","e04","e05","e06","e07"):
                from v02_pitch_evidence import verify_interval as verify_pitch
                pitch.append(verify_pitch(r,v,cp))
            if batch_id in ("e03","e04","e05","e06","e07"):
                from v02_whole_evidence import verify_whole
                need(("whole" in r)==(v["section"]==0),"whole per valid source")
                if v["section"]==0:whole.append(verify_whole(r,v,cp))
            if batch_id in ("e04","e05","e06","e07"):
                from v02_production_evidence import verify
                need(("production" in r)==(v["section"]==0),"production per source")
                if v["section"]==0:production.append(verify(r,v,cp))
            if batch_id in ("e05","e06","e07"):
                from v02_tonal_evidence import verify
                need(("tonal" in r)==(v["section"]==0),"tonal per source")
                if v["section"]==0:tonal.append(verify(r,v,cp))
            if batch_id in ("e06","e07"):
                from v02_timbre_evidence import verify
                need(("timbre" in r)==(v["section"]==0),"timbre per source")
                if v["section"]==0:timbre.append(verify(r,v,cp))
        for n,r in zip(ords,b["rows"]):
            a={key:r["seal"][key] for key in ("source_sha256","build_id","seal_sha256")};h=a["source_sha256"]
            need(h==r["source_sha256"] and all(sap.pin(v) for v in a.values()),"sealed anchor")
            members[n]=dict(anchor=a,clock=r["clock"],root=d/("delivery-"+h)/"published")
            native_seconds+=sum(r["process_seconds"]);source_seconds+=r["clock"]["frame_count"]/r["clock"]["sample_rate_hz"]
            for o in r["observed"]:
                if "wait4_peak_rss_bytes" in o:native_peak=max(native_peak,o["wait4_peak_rss_bytes"])
    need(sorted(members)==ns and len(observed)==len(items)==z["candidate_calls"],"complete actual members")
    return z,members,observed,items,dict(source_seconds=source_seconds,native_process_seconds=native_seconds,native_peak_rss_bytes=native_peak or None,clock_calls=z["clock_calls"],prior_failed_attempt_clock_calls=prior_clocks,extension_rhythm=rhythm,extension_gap=gap,extension_pitch=pitch,extension_whole=whole,extension_production=production,extension_tonal=tonal,extension_timbre=timbre)
def run(w,root,dest,pin,head):
    need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh output")
    return consume(w,root,dest,pin,head,load(w,root,pin),batch_id="b4",cohort="B4_ENGINEERING",source_head=HEAD)

def consume(w,root,dest,pin,head,loaded,*,batch_id,cohort,source_head):
    need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh output")
    tick=time.monotonic();z,members,obs,items,resources=loaded;need(bool(members),"no valid sources")
    rhythm=resources.pop("extension_rhythm",[]);gap=resources.pop("extension_gap",[]);pitch=resources.pop("extension_pitch",[]);whole=resources.pop("extension_whole",[]);production=resources.pop("extension_production",[]);tonal=resources.pop("extension_tonal",[]);timbre=resources.pop("extension_timbre",[])
    by={v["anchor"]["source_sha256"]:v for v in members.values()}
    def auth(s,b,h):
        return s in by and by[s]["anchor"]==dict(source_sha256=s,build_id=b,seal_sha256=h)
    def locate(a):
        need(auth(a["source_sha256"],a["build_id"],a["seal_sha256"]),"consumer authority");return by[a["source_sha256"]]["root"]
    anchors=[m["anchor"] for m in members.values()]
    q=k.query(locate,anchors,authorize=auth);l=lib.library(locate,anchors,authorize=auth)
    summary=corpus.summarize(q,l,20);need({v["anchor"]["source_sha256"] for v in q["members"]}==set(by),"K02 membership")
    for v in q["members"]:
        m=by[v["anchor"]["source_sha256"]];need(v["anchor"]==m["anchor"] and v["clock"]==m["clock"],"K02 source/clock readback")
    dest.mkdir(mode=0o700)
    qp=i.write_private(dest/"query.private.json",q);lp=i.write_private(dest/"library.private.json",l)
    need(e.load_pinned(dest/"query.private.json",qp)==q and e.load_pinned(dest/"library.private.json",lp)==l,"K02 readback")
    report=fb.aggregate(obs);report["format"]="audio-kg-r82-"+batch_id+"-capability-feedback/1";report["scope"]="ENGINEERING_FEEDBACK_ONLY";report["planned"]=20;report["failed"]=[r["ordinal"] for r in z["failures"]]
    report["first_planned_denominator_seconds"]=400;report["first_planned_coverage"]={k:v*report["first"]["seconds"]/400 for k,v in report["first"]["coverage"].items()}
    cap=fb.persist(dest/"capability",obs,report)
    preds,budgets=bridge.build(items,cohort=cohort)
    dbpath=dest/"song-evidence.sqlite";db=sqlite3.connect(dbpath)
    try:
        counts=view.create(db,members,obs,preds,[])
        rhythm_summary=None
        if batch_id in ("e01","e02","e03","e04","e05","e06","e07"):
            from v02_rhythm_evidence import persist,check_gap
            check_gap(gap,preds);rhythm_summary=persist(db,rhythm)
            counts["rhythm"]=len(rhythm)
        pitch_summary=None
        if batch_id in ("e02","e03","e04","e05","e06","e07"):
            from v02_pitch_evidence import persist as persist_pitch
            pitch_summary=persist_pitch(db,pitch);counts["pitch"]=len(pitch)
        whole_summary=None
        if batch_id in ("e03","e04","e05","e06","e07"):
            from v02_whole_evidence import persist as persist_whole
            whole_summary=persist_whole(db,whole);counts["whole"]=len(whole)
        production_summary=None
        if batch_id in ("e04","e05","e06","e07"):
            from v02_production_evidence import persist
            production_summary=persist(db,production);counts["production"]=len(production)
        tonal_summary=None
        if batch_id in ("e05","e06","e07"):
            from v02_tonal_evidence import persist
            tonal_summary=persist(db,tonal);counts["tonal"]=len(tonal)
        timbre_summary=None
        if batch_id in ("e06","e07"):
            from v02_timbre_evidence import persist
            timbre_summary=persist(db,timbre);counts["timbre"]=len(timbre)
        alignment_summary=None
        if batch_id=="e07":
            from v02_alignment_evidence import persist
            alignment_summary=persist(db);counts["alignment"]=len(members)
        policy={}
        for kind,cond in (("first","h.section=0"),("representative","h.section!=0")):
            d={}
            for r,n,total in db.execute("SELECT h.route,SUM(1.0*h.labeled_frames/CAST(json_extract(s.clock_json,'$.sample_rate_hz') AS REAL)),SUM(1.0*(i.hi-i.lo)/CAST(json_extract(s.clock_json,'$.sample_rate_hz') AS REAL)) FROM harmony h JOIN interval i USING(ordinal,section) JOIN song s USING(ordinal) WHERE "+cond+" GROUP BY h.route"):
                d[r]=dict(labeled_seconds=n,seconds=total,coverage=n/total)
            policy[kind]=d
        out=sqlite3.connect(dest/"analysis.sqlite")
        try:
            out.execute("CREATE TABLE analysis(ordinal INTEGER PRIMARY KEY,source_sha256 TEXT NOT NULL UNIQUE,body TEXT NOT NULL)")
            stats=[]
            with out:
                for n in sorted(members):
                    v=analysis.project(db,n,route="gap_all" if batch_id in ("e01","e02","e03","e04","e05","e06","e07") else "raw_fusion")
                    if batch_id in ("e01","e02","e03","e04","e05","e06","e07"):
                        from v02_rhythm_evidence import add_findings
                        add_findings(db,v,n)
                    if batch_id in ("e02","e03","e04","e05","e06","e07"):
                        from v02_pitch_evidence import add_findings as add_pitch_findings
                        add_pitch_findings(db,v,n)
                    if batch_id in ("e03","e04","e05","e06","e07"):
                        from v02_whole_evidence import add_findings as add_whole_findings
                        add_whole_findings(db,v,n)
                    if batch_id in ("e04","e05","e06","e07"):
                        from v02_production_evidence import add_findings
                        add_findings(db,v,n)
                    if batch_id in ("e05","e06","e07"):
                        from v02_tonal_evidence import add_findings
                        add_findings(db,v,n)
                    if batch_id in ("e06","e07"):
                        from v02_timbre_evidence import add_findings
                        add_findings(db,v,n)
                    if batch_id=="e07":
                        from v02_alignment_evidence import add_findings
                        add_findings(db,v,n)
                    out.execute("INSERT INTO analysis VALUES(?,?,?)",(n,v["anchor"]["source_sha256"],analysis.encode(v).decode()))
                    lines=[f"# Song {n} — engineering technical candidates","", ("Independent accuracy NOT_ASSESSED; professional review MISSING; whole-song candidate structure, not verified section labels." if batch_id in ("e03","e04","e05","e06","e07") else "Independent accuracy NOT_ASSESSED; professional review MISSING; whole-song diagnosis not performed in this batch."),""]
                    for key,d in v["dimensions"].items():
                        lines.extend([f"## {key}: {d['state']}",""])
                        for finding in d["findings"]:lines.extend([json.dumps(finding,sort_keys=True,ensure_ascii=False),""])
                    if batch_id in ("e02","e03","e04","e05","e06","e07"):
                        lines.extend(["## Mixed-signal pitch candidates (not vocal melody)","",json.dumps(v["mix_pitch"],sort_keys=True,ensure_ascii=False),""])
                    lines.extend(["## Conditional arrangement preparation",""])
                    for action in v["conditional_actions"]:lines.extend([json.dumps(action,sort_keys=True,ensure_ascii=False),""])
                    md=dest/(f"{batch_id.upper()}-{n:02d}.md" if batch_id in ("e01","e02","e03","e04","e05","e06","e07") else f"D{n}.md");md.write_text("\n".join(lines)+"\n",encoding="utf-8");md.chmod(0o600)
                    need(json.loads(out.execute("SELECT body FROM analysis WHERE ordinal=?",(n,)).fetchone()[0])==v,"technical readback")
                    stats.append(dict(ordinal=n,findings=sum(len(d["findings"]) for d in v["dimensions"].values()),dimensions=sum(d["state"]!="MISSING" for d in v["dimensions"].values()),conditional_actions=len(v["conditional_actions"]),markdown_sha256=sap.file_sha(md)))
                    if batch_id in ("e02","e03","e04","e05","e06","e07"):stats[-1]["mix_pitch_findings"]=len(v["mix_pitch"]["findings"])
            need(out.execute("PRAGMA integrity_check").fetchone()==("ok",),"analysis integrity")
        finally:out.close()
    finally:db.close()
    for f in (dbpath,dest/"analysis.sqlite",dest/"capability"/"capability-evidence.sqlite",dest/"capability"/"feedback.json"):f.chmod(0o600)
    need(sap.file_sha(root/"result.private.json")==pin,"unchanged terminal")
    result=dict(format="audio-kg-r82-"+batch_id+"-feedback-consumption/1",head=head,source_head=source_head,source_receipt=pin,scope="ENGINEERING_FEEDBACK_ONLY",planned=20,valid=len(members),failed=[r["ordinal"] for r in z["failures"]],capability=cap,policy=policy,budgets=budgets,consumer=summary,query_file_sha256=qp,library_file_sha256=lp,counts=counts,technical=stats,sqlite_sha256=sap.file_sha(dbpath),analysis_sqlite_sha256=sap.file_sha(dest/"analysis.sqlite"),resources=resources,elapsed_seconds=time.monotonic()-tick,independent_accuracy="NOT_ASSESSED",professional_review="MISSING",whole_song="NOT_RUN",final_access=0,new_audio_calls=0,acceptedClaims=0)
    if batch_id in ("e01","e02","e03","e04","e05","e06","e07"):result.update(batch=batch_id.upper(),rhythm=rhythm_summary,conditional_hpss_calls=sum(x["conditional_hpss_calls"] for x in gap),audit_only_hpss_calls=sum(x["audit_only_hpss_calls"] for x in gap),audit_only_seconds=sum(x["audit_only_seconds"] for x in gap))
    if batch_id in ("e02","e03","e04","e05","e06","e07"):result.update(pitch=pitch_summary,adoption="PENDING_EVIDENCE_DECISION")
    if batch_id in ("e03","e04","e05","e06","e07"):result.update(whole_song="CANDIDATE_DIAGNOSTICS",whole_structure=whole_summary)
    if batch_id in ("e04","e05","e06","e07"):result.update(production=production_summary)
    if batch_id in ("e05","e06","e07"):result.update(tonal=tonal_summary)
    if batch_id in ("e06","e07"):result.update(timbre=timbre_summary)
    if batch_id=="e07":result.update(alignment=alignment_summary)
    h=i.write_private(dest/"result.private.json",result);print(batch_id.upper()+"_FEEDBACK "+json.dumps(dict(result_sha256=h,**result),sort_keys=True,allow_nan=False),flush=True)
class Tests(unittest.TestCase):
    def test_terminal(self):
        z=dict(format="audio-kg-r82-b4-engineering/1",head=HEAD,partition_sha256=PART,scope="ENGINEERING_FEEDBACK_ONLY",planned=20,final_access=0,acceptedClaims=0,independent_accuracy="NOT_ASSESSED",waves=[dict(start=s,valid=list(range(s,s+4)),actual_calls=8,candidate_calls=6) for s in STARTS],failures=[],native_calls=40,candidate_calls=30)
        self.assertEqual(terminal(z)[0],list(range(61,81)))
        z["waves"][0]["valid"][0]=81
        with self.assertRaises(ValueError):terminal(z)
    def test_policy(self):
        r=[dict(start_frame=0,end_frame=20,label=None)];x=dict(key=[61,0],source="test",rate=1,lo=0,hi=20,routes={k:r for k in bridge.BASE})
        with self.assertRaises(ValueError):bridge.build([x])
        z,b=bridge.build([x],cohort="B4_ENGINEERING");self.assertEqual(len(z[(61,0)]["predictions"]),9)
        x["key"]=[81,0]
        with self.assertRaises(ValueError):bridge.build([x],cohort="B4_ENGINEERING")
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:run(P(sys.argv[1]),P(sys.argv[2]),P(sys.argv[3]),sys.argv[4],sys.argv[5])
