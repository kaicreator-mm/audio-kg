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
COHORT="57606f1933f8a38384adce5c5f199547f0e1ad483c5944c57f52c39607546a2a"
WAVES=[
 ("v02-r1-e08-d03-batch-315-0771052c","435640a2ae263676ca703a9e46830aecec68835509f53870278fa92c102e2346",[4,12]),
 ("v02-r1-e08-d03-scale01-315-ec3f588f","afb20bd873dfa2111f4d9248410c0c64a8cbc21690aca10d9b1a09481faa1473",[10,17,13]),
 ("v02-r1-e08-d03-scale02-315-6af9f18d","388a3f37604559335263e54bbcf501f2833c010d55fe125cfe04399b866f21d9",[18,15]),
 ("v02-r1-e08-d03-scale03-315-c8a83845","1a3b9590d27e4f8cf712e1072add4febb75533b1780c9a424fee9e33dc61df03",[9,7,14]),
 ("v02-r1-e08-d03-scale04-315-c2ff8b34","5bda08b58aa9a20c0f4c420b0b94988557a36a1fc9c646b716640d9f823c8005",[2,16,19]),
 ("v02-r1-e08-d03-scale05-315-2e9a004f","f26fdfd598ac147ea244513a5f6fdbd89a85f579145a92bdb251b2adc7b955c3",[3,8]),
 ("v02-r1-e08-d03-scale06-315-13558a2d","346c47c8b6203c634ecb58f27f28e0409ad0526f71e035f08d9e6b6fcab7bb36",[11,5])]
def pin(p,h):
    j.need(p.is_file() and not p.is_symlink() and j.digest(p)==h,"checkpoint pin")
    return json.loads(p.read_bytes())
def source_root(w,n):
    if n==1:return w/"v02-r1-e08-sap-witness-315-6c6a69cf/job/sap-witness-01/1/outputs/delivery/published"
    if n in (2,3):return w/("v02-r1-e08-sap-batch-315-eede806c/job/sap-%02d/1/outputs/delivery/published"%n)
    return w/("v02-r1-e08-sap-suffix-315-ae0d7bed/job/sap-%02d/1/outputs/delivery/published"%n)
def main(w,out):
    q=pin(w/"v02-r1-e08-sap-cumulative-244-a9ab9245.json",COHORT)
    d=w/"v02-r1-e08-d03-full-315-2feebe39"
    first=pin(d/"result.private.json","d9e516320ab93aee6ef0254e1ea864c01f34d8993bcd4431778b009823712e81")
    todo=[(1,d/"job",first)]
    for name,h,ns in WAVES:
        d=w/name;v=pin(d/"result.private.json",h)
        j.need(v["actual"]==len(ns) and [a["ordinal"] for a in v["rows"]]==ns,"fixed wave")
        todo.extend((r["ordinal"],d/("job-%02d"%r["ordinal"]),r) for r in v["rows"])
    j.need(len(todo)==18 and {r[0] for r in todo}==set(range(1,21))-{6,20},"cohort census membership")
    rows=[]
    for n,job,z in todo:
        key="d03-full-%02d"%n;j.need(j.status(job,z["plan_sha256"])["states"]=={key:"DONE"},"producer DONE")
        a=job/key/"1";t=pin(a/"terminal.json",z["terminal_sha256"]);v=pin(a/"outputs/result.json",z["result_sha256"])
        j.need(t["worker_exit"]==t["validator_exit"]==v["acceptedClaims"]==0 and v["ordinal"]==n,"candidate producer")
        clock=v["clock"];R=clock["sample_rate_hz"];N=clock["frame_count"]
        s=next(r for r in q["rows"] if r["ordinal"]==n)
        root=source_root(w,n)/v["source_sha256"]/s["build_id"]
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
    checks={r["ordinal"]:r["intervals"] for r in rows if r["ordinal"] in (1,4,12)}
    j.need(checks=={1:346,4:316,12:553},"normalization witness cross-check")
    out0=dict(format="audio-kg-e08-d03-retained-capacity-census/1",scope="RETAINED_EVENT_GEOMETRY_SCREENING_NOT_NORMALIZED_STAGE_PROOF",cohort_sha256=COHORT,rows=rows,actual=18,known_witness_crosschecks=checks,model_calls=0,new_decode_calls=0,acceptedClaims=0)
    j.atomic(out/"result.private.json",out0);print("D03_CENSUS_RESULT "+json.dumps(dict(checkpoint_sha256=j.digest(out/"result.private.json"),**out0),sort_keys=True),flush=True)
if __name__=="__main__":main(P(sys.argv[1]),P(sys.argv[2]))
