"""Read-only capacity screening of completed retained E08 song features.
No normalization, stage, audio/model execution or seal change.
"""
import json,pathlib,sys
import sap
import v02_durable_job as j
import vocal_runs
import s03_feature_references as fr
import s03_geometry_join as join
P=pathlib.Path
def pin(p,h):
    j.need(p.is_file() and not p.is_symlink() and j.digest(p)==h,"checkpoint pin")
    return json.loads(p.read_bytes())
def member_set(rows,expected):
    found=[x["ordinal"] for x in rows]
    j.need(len(found)==len(set(found)) and set(found)==set(expected),"fixed unique members")
def main(w,out,descriptor,dh):
    cfg=pin(descriptor,dh)
    j.need(cfg["format"]=="audio-kg-e09-capacity-screen-request/1" and cfg["acceptedClaims"]==0 and cfg["batch"]=="E09" and cfg["scope"]=="READ_ONLY_CAPACITY_SCREEN","census scope")
    base=w/cfg["base_root"];q=pin(base/"result.private.json",cfg["base_sha256"])
    j.need(q["actual"]==17 and q["acceptedClaims"]==0,"base batch")
    parents={x["ordinal"]:(base,x["result"]) for x in q["rows"] if x["state"]=="DONE" and x["worker_exit"]==x["validator_exit"]==0}
    prior=w/cfg["prior_root"];pt=pin(prior/"job/sap-19/1/terminal.json",cfg["prior_terminal_sha256"]);pv=pin(prior/"job/sap-19/1/outputs/result.json",cfg["prior_result_sha256"])
    j.need(pt["state"]=="DONE" and pt["worker_exit"]==pt["validator_exit"]==0 and pv["ordinal"]==19 and 19 not in parents,"prior witness")
    parents[19]=(prior,pv)
    j.need(set(parents)==set(range(1,21))-{3,10} and all(v["batch"]=="E09" and v["acceptedClaims"]==0 and v["final_access"]==0 for _,v in parents.values()),"base scope")
    todo=[]
    for item in cfg["waves"]:
        d=w/item["root"];v=pin(d/"result.private.json",item["sha256"])
        j.need(v["actual"]==len(v["rows"]) and v["membership_sha256"]==cfg["membership_sha256"] and v["acceptedClaims"]==0,"producer wave")
        member_set(v["rows"],item["ordinals"])
        todo.extend((z["ordinal"],d/("job-%02d"%z["ordinal"]),z) for z in v["rows"])
    member_set([dict(ordinal=n) for n,_,_ in todo],cfg["members"])
    j.need(set(cfg["members"])<=set(parents),"valid completed subset")
    rows=[]
    for n,job,z in todo:
        key="d03-full-%02d"%n;j.need(j.status(job,z["plan_sha256"])["states"]=={key:"DONE"},"producer DONE")
        a=job/key/"1";t=pin(a/"terminal.json",z["terminal_sha256"]);v=pin(a/"outputs/result.json",z["result_sha256"])
        j.need(t["worker_exit"]==t["validator_exit"]==v["acceptedClaims"]==0 and v["ordinal"]==n,"candidate producer")
        clock=v["clock"];R=clock["sample_rate_hz"];N=clock["frame_count"]
        br,bv=parents[n];s=bv["seal"]
        j.need(s["source_sha256"]==v["source_sha256"] and bv["ordinal"]==n,"parent source")
        root=br/"job"/("sap-%02d"%n)/"1/outputs/delivery/published"/v["source_sha256"]/s["build_id"]
        # Verify exact seal manifest and selected event bytes, not full audio.
        seal=pin(root/"seal.json",s["seal_sha256"])
        j.need(seal["build_id"]==s["build_id"] and seal["content_sha256"]==v["source_sha256"] and j.digest(root/"manifest.sqlite")==seal["manifest_sqlite_sha256"],"parent anchor")
        db=sap.ro(root/"manifest.sqlite")
        try:
            j.need(db.execute("SELECT content_sha256,frame_count,sample_rate_hz,source_channels FROM package").fetchone()==(v["source_sha256"],N,R,clock["source_channels"]),"parent clock")
            arts={k:(path,h) for k,path,h in db.execute("SELECT id,path,sha256 FROM artifact")}
        finally:db.close()
        events={}
        for k in ("beats","chords","sections"):
            if k not in arts:events[k]=[];continue
            path,h=arts[k];raw=sap.safe(root,path).read_bytes();j.need(j.sha(raw)==h,"parent event asset")
            events[k]=[json.loads(line) for line in raw.splitlines()]
        quality=json.loads(sap.safe(root,arts["quality"][0]).read_bytes());j.need(j.digest(root/arts["quality"][0])==arts["quality"][1],"parent quality")
        acoustic=sum(b["windows"] for i,b in quality["numeric_quality"].items() if quality["observations"][i]["role"]=="acoustic")
        for k in ("notes","activity"):
            hits=[]
            for b in v["blocks"]:
                iv=b["interval"];rel="blocks/%09d/events/%s.jsonl"%(iv[0],k);ref=t["artifacts"].get(rel)
                if ref is None:continue
                data=sap.safe(a/"outputs",rel).read_bytes();j.need(j.sha(data)==ref["sha256"] and len(data)==ref["bytes"],"D03 event pin")
                hits.extend(json.loads(line) for line in data.splitlines())
            events[k]=hits
        j.need(len(events["notes"])==v["note_candidates"] and len(events["activity"])==v["activity_events"],"D03 counts")
        notes=[x for x in events["notes"] if x["state"]=="CANDIDATE"];runs=vocal_runs.measure(events["notes"],[],N,R)["runs"];groups,_=fr.beat_spans(events["beats"],clock)
        sections=[x for x in events["sections"] if x["state"]=="CANDIDATE"]
        iv=[(x["start_frame"],x["end_frame"]) for x in notes+runs+groups+sections if x["end_frame"]-x["start_frame"]<=30*R]
        targets=[(x["start_frame"],x["end_frame"]) for k in sorted(events) for x in events[k]]
        matches,checks=join.pairs(iv,targets)
        # Native numeric window count: one whole-second pitch/timbre row per second.
        windows=acoustic+2*(v["feature_interval"][1]//R)
        row=dict(ordinal=n,rate=R,intervals=len(iv),notes=len(notes),runs=len(runs),beat_groups=len(groups),section_candidates=len(sections),events=len(targets),relation_candidates=len(matches),join_checks=checks,feature_windows=windows,legacy_feature_pair_upper=len(iv)*windows,interval_limit_512_pass=len(iv)<=512,relation_limit_24000_pass=len(matches)<=24000,feature_pair_limit_1M_pass=len(iv)*windows<=1000000)
        rows.append(row)
    rows.sort(key=lambda z:z["ordinal"])
    out0=dict(format="audio-kg-e09-d03-retained-capacity-census/1",scope="RETAINED_EVENT_GEOMETRY_SCREENING_NOT_NORMALIZED_STAGE_PROOF",descriptor_sha256=dh,base_sha256=cfg["base_sha256"],membership_sha256=cfg["membership_sha256"],rows=rows,actual=len(rows),model_calls=0,new_decode_calls=0,acceptedClaims=0)
    j.atomic(out/"result.private.json",out0);print("D03_CENSUS_RESULT "+json.dumps(dict(checkpoint_sha256=j.digest(out/"result.private.json"),**out0),sort_keys=True),flush=True)
if __name__=="__main__":main(P(sys.argv[1]),P(sys.argv[2]),P(sys.argv[3]),sys.argv[4])
