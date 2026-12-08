"""Reopen actual engineering feedback assets without new audio calls."""
import pathlib,sys,json,sqlite3,collections,unittest
import v02_exposure_control as e
import v02_local_intake as i
P=pathlib.Path
def verify_markdown(raw,n,v):
    text=raw.decode("utf-8")
    i.need(text.startswith(f"# Song {n} — engineering technical candidates\n"),"Markdown source ordinal")
    objs=[a for a in v["conditional_actions"]]+[f for d in v["dimensions"].values() for f in d["findings"]]
    if "mix_pitch" in v:objs.append(v["mix_pitch"])
    expected=collections.Counter(json.dumps(x,sort_keys=True,ensure_ascii=False) for x in objs)
    i.need(collections.Counter(line for line in text.splitlines() if line.startswith("{"))==expected,"Markdown exact knowledge JSON")
def readback(src,root,source_pin,head,batch,receipt_path=None):
    s=e.load_pinned(src/"result.private.json",source_pin)
    raw=(root/"result.private.json").read_bytes();feedback_pin=i.digest(raw);b=e.load_pinned(root/"result.private.json",feedback_pin)
    i.need(s["format"]=="audio-kg-r82-"+batch.lower()+"-engineering/1" and b["format"]=="audio-kg-r82-"+batch.lower()+"-feedback-consumption/1" and b["batch"]==batch and b["head"]==head and b["source_head"]==s["head"] and b["source_receipt"]==source_pin and b["planned"]==s["planned"]==20 and b["final_access"]==b["new_audio_calls"]==b["acceptedClaims"]==s["final_access"]==s["acceptedClaims"]==0,"exact batch receipts")
    valid=[n for w in s["waves"] for n in w["valid"]]
    i.need(sorted(valid)==[x["ordinal"] for x in b["technical"]] and len(valid)==b["valid"] and sorted(valid+b["failed"])==list(range(1,21)) and b["failed"]==[x["ordinal"] for x in s["failures"]],"fixed denominator")
    receipt_count=0
    for w in s["waves"]:
        if not w["valid"]:continue
        d=src/("wave-"+str(w["start"]))
        for file,key in (("batch-result.json","batch_sha256"),("candidate-tools/result.private.json","candidate_sha256")):
            e.load_pinned(d/file,w[key]);receipt_count+=1
    for file,p in (("song-evidence.sqlite",b["sqlite_sha256"]),("analysis.sqlite",b["analysis_sqlite_sha256"]),("query.private.json",b["query_file_sha256"]),("library.private.json",b["library_file_sha256"]),("capability/capability-evidence.sqlite",b["capability"]["sqlite_sha256"])):
        i.need(i.digest((root/file).read_bytes())==p,"asset pin")
    def ro(path):return sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
    db=ro(root/"song-evidence.sqlite");ad=ro(root/"analysis.sqlite")
    try:
        for conn in (db,ad):i.need(conn.execute("PRAGMA integrity_check").fetchone()==("ok",) and not conn.execute("PRAGMA foreign_key_check").fetchall(),"database integrity")
        for k,n in b["counts"].items():
            i.need(k in ("song","interval","harmony","structure","whole","rhythm","pitch","production","tonal","timbre","alignment"),"known table")
            i.need(db.execute("SELECT count(*) FROM "+k).fetchone()==(n,),"table count")
        i.need(ad.execute("SELECT count(*) FROM analysis").fetchone()==(len(valid),),"analysis count")
        whole_refs=0;pitch_refs=0;rhythm_refs=0;production_refs=0;tonal_refs=0;timbre_refs=0;alignment_refs=0
        for t in b["technical"]:
            n=t["ordinal"];md=(root/f"{batch}-{n:02d}.md").read_bytes();i.need(i.digest(md)==t["markdown_sha256"],"Markdown pin")
            source,body=ad.execute("SELECT source_sha256,body FROM analysis WHERE ordinal=?",(n,)).fetchone();v=json.loads(body)
            a=db.execute("SELECT source_sha256,build_id,seal_sha256,clock_json FROM song WHERE ordinal=?",(n,)).fetchone()
            i.need(source==a[0] and v["anchor"]==dict(zip(("source_sha256","build_id","seal_sha256"),a[:3])) and v["clock"]==json.loads(a[3]) and v["dimensions"]["lyric_melody"]["state"]==v["dimensions"]["vocal"]["state"]=="MISSING","song scope")
            verify_markdown(md,n,v)
            i.need(sum(len(d["findings"]) for d in v["dimensions"].values())==t["findings"] and sum(d["state"]!="MISSING" for d in v["dimensions"].values())==t["dimensions"] and len(v["conditional_actions"])==t["conditional_actions"],"technical counts")
            for finding in v.get("mix_pitch",{}).get("findings",[]):
                ref=finding["evidence"];p=db.execute("SELECT evidence_sha256,body FROM pitch WHERE ordinal=? AND section=?",(n,ref["section"])).fetchone()
                i.need(p is not None and p[0]==ref["receipt_sha256"] and json.loads(p[1])["source_sha256"]==source and json.loads(p[1])["summary"]==finding["observation"]["paired"],"pitch reference");pitch_refs+=1
            for finding in v["dimensions"]["rhythm"]["findings"]:
                ref=finding["evidence"];p=db.execute("SELECT evidence_sha256,body FROM rhythm WHERE ordinal=? AND section=?",(n,ref["section"])).fetchone()
                i.need(p is not None and p[0]==ref["receipt_sha256"] and len(json.loads(p[1])["beats"])==finding["observation"]["beat_events"],"rhythm reference");rhythm_refs+=1
            if batch in ("E03","E04","E05","E06","E07"):
                p=db.execute("SELECT evidence_sha256,result_json FROM whole WHERE ordinal=?",(n,)).fetchone();i.need(p is not None,"whole row");z=json.loads(p[1])
                fs=v["dimensions"]["structure"]["findings"];i.need(len(fs)==4 and z["interval"]==[0,v["clock"]["frame_count"]],"whole delivery")
                for finding in fs:
                    ref=finding["evidence"];i.need(ref["table"]=="whole" and ref["receipt_sha256"]==p[0] and ref["ordinal"]==n and finding["interval"]==z["interval"],"whole reference")
                    if ref.get("method")=="checkerboard_novelty":i.need(finding["observation"]["boundaries"]==z["novelty"][ref["route"]]["boundaries"],"novelty readback")
                    else:i.need(finding["observation"]["examples"]==z["temporal_diagnostics"][ref["route"]]["temporal"]["sequence_candidates"][:3],"repeat readback")
                    whole_refs+=1
            if batch in ("E04","E05","E06","E07"):
                q=db.execute("SELECT evidence_sha256,body FROM production WHERE ordinal=?",(n,)).fetchone();fs=v["dimensions"]["production"]["findings"]
                i.need(q is not None and len(fs)==1 and fs[0]["evidence"]["receipt_sha256"]==q[0] and fs[0]["observation"]["summary"]==json.loads(q[1])["summary"],"production reference");production_refs+=1
            if batch in ("E05","E06","E07"):
                q=db.execute("SELECT evidence_sha256,body FROM tonal WHERE ordinal=?",(n,)).fetchone();fs=[f for f in v["dimensions"]["harmony"]["findings"] if f["evidence"]["table"]=="tonal"]
                i.need(q is not None and len(fs)==1 and fs[0]["evidence"]["receipt_sha256"]==q[0] and fs[0]["observation"]==json.loads(q[1])["routes"],"tonal reference");tonal_refs+=1
            if batch in ("E06","E07"):
                q=db.execute("SELECT evidence_sha256,body FROM timbre WHERE ordinal=?",(n,)).fetchone();fs=[f for f in v["dimensions"]["arrangement"]["findings"] if f["evidence"]["table"]=="timbre"]
                i.need(q is not None and len(fs)==1 and fs[0]["evidence"]["receipt_sha256"]==q[0] and fs[0]["observation"]==json.loads(q[1])["summary"],"timbre reference");timbre_refs+=1
            if batch=="E07":
                from v02_alignment_evidence import reopen
                z,alignment_pin=reopen(db,n);fs=v["dimensions"]["overall"]["findings"]
                i.need(len(fs)==1 and fs[0]["evidence"]["receipt_sha256"]==alignment_pin and fs[0]["observation"]==z["summary"],"alignment reference");alignment_refs+=1
        i.need(pitch_refs==b["counts"].get("pitch",0) and rhythm_refs==b["counts"].get("rhythm",0) and whole_refs==4*b["counts"].get("whole",0) and production_refs==b["counts"].get("production",0) and tonal_refs==b["counts"].get("tonal",0) and timbre_refs==b["counts"].get("timbre",0) and alignment_refs==b["counts"].get("alignment",0),"consumed reference counts")
    finally:db.close();ad.close()
    out=dict(format="audio-kg-r82-extension-feedback-readback/1",batch=batch,head=head,source_receipt=source_pin,feedback_sha256=feedback_pin,source_receipts=receipt_count,markdown=len(valid),analysis_rows=len(valid),whole_findings=whole_refs,production_findings=production_refs,tonal_findings=tonal_refs,timbre_findings=timbre_refs,alignment_findings=alignment_refs,pitch_findings=pitch_refs,rhythm_findings=rhythm_refs,valid=len(valid),failed=b["failed"],final_access=0,new_audio_calls=0,acceptedClaims=0)
    h=i.write_private(receipt_path if receipt_path is not None else root/"readback.private.json",out);print("EXTENSION_READBACK "+json.dumps(dict(result_sha256=h,**out),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_markdown(self):
        v=dict(dimensions=dict(harmony=dict(findings=[{"x":1}])),conditional_actions=[{"y":2}],mix_pitch={"state":"ABSTAIN"})
        raw=("# Song 1 — engineering technical candidates\n\n"+json.dumps({"x":1})+"\n"+json.dumps({"y":2})+"\n"+json.dumps(v["mix_pitch"])+"\n").encode()
        verify_markdown(raw,1,v)
        with self.assertRaises(ValueError):verify_markdown(raw,2,v)
        with self.assertRaises(ValueError):verify_markdown(raw.replace(b'"x": 1',b'"x": 3'),1,v)
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:readback(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3],sys.argv[4],sys.argv[5],P(sys.argv[6]) if len(sys.argv)>6 else None)
