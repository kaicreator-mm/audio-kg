"""Reopen E02 actual deliverables and select E03 disjoint engineering cohort."""
import pathlib,sys,json,sqlite3,unittest
import v02_extension_proposal as p
import v02_e02_proposal as prev
import v02_exposure_control as e
import v02_local_intake as i
P=pathlib.Path
E02="ca3c74a1e1bd490e16b6329bf17ee0f6e686d0fdd19dfda3423edabe6f84214d"
BASE="438860d30a4169f4b7aa7698a9dcaa60c9e32a61f2704532ab8aee9d7fb4327d"
SOURCE="f5a0f0d4f2cf6ff870146cf9b08f0a28aa5ad30a8557e9cd64f80f8b502251d7"
SEED="r82-extension-E03-v1"
def choose(z,g,part,a,b):
    i.need(prev.choose(z,g,part,a)["members"]==b["members"] and b["batch"]=="E02" and b["prior_extension_sha256"]==prev.E01,"reproduced prior cohorts")
    return p.choose(z,g,part,prior_members=[x["source_sha256"] for r in (a,b) for x in r["members"]],seed=SEED)
def md(n,v):
    lines=[f"# Song {n} — engineering technical candidates","","Independent accuracy NOT_ASSESSED; professional review MISSING; whole-song diagnosis not performed in this batch.",""]
    for key,d in v["dimensions"].items():
        lines.extend([f"## {key}: {d['state']}",""])
        for finding in d["findings"]:lines.extend([json.dumps(finding,sort_keys=True,ensure_ascii=False),""])
    # Consumer iterated the original dimension order; encoded database body sorts keys.
    # Verify blocks by contents, not by dictionary order.
    return lines
def readback(w):
    root=w/"v02-e02-feedback-244-8ac1ebe1";src=w/"v02-e02-engineering-244-88cf6cc2"
    b=e.load_pinned(root/"result.private.json",BASE);s=e.load_pinned(src/"result.private.json",SOURCE)
    i.need(b["source_receipt"]==SOURCE and b["valid"]==19 and b["failed"]==[17] and s["failures"]==[dict(ordinal=17,status="DECODER_FAILED")] and b["final_access"]==b["new_audio_calls"]==b["acceptedClaims"]==0,"actual E02 receipt")
    receipts=0
    for wave in s["waves"]:
        d=src/("wave-"+str(wave["start"]))
        for name,key in (("batch-result.json","batch_sha256"),("candidate-tools/result.private.json","candidate_sha256")):
            e.load_pinned(d/name,wave[key]);receipts+=1
    for path,key in (("song-evidence.sqlite","sqlite_sha256"),("analysis.sqlite","analysis_sqlite_sha256"),("query.private.json","query_file_sha256"),("library.private.json","library_file_sha256")):
        i.need(i.digest((root/path).read_bytes())==b[key],"asset pin")
    i.need(i.digest((root/"capability/capability-evidence.sqlite").read_bytes())==b["capability"]["sqlite_sha256"],"capability pin")
    db=sqlite3.connect((root/"song-evidence.sqlite").resolve().as_uri()+"?mode=ro",uri=True)
    ad=sqlite3.connect((root/"analysis.sqlite").resolve().as_uri()+"?mode=ro",uri=True)
    try:
        for c in (db,ad):i.need(c.execute("PRAGMA integrity_check").fetchone()==("ok",) and not c.execute("PRAGMA foreign_key_check").fetchall(),"sqlite integrity")
        i.need(db.execute("SELECT count(*) FROM pitch").fetchone()==(27,) and ad.execute("SELECT count(*) FROM analysis").fetchone()==(19,),"readback denominator")
        for t in b["technical"]:
            n=t["ordinal"];raw=(root/f"E02-{n:02d}.md").read_bytes();i.need(i.digest(raw)==t["markdown_sha256"],"markdown pin")
            source,body=ad.execute("SELECT source_sha256,body FROM analysis WHERE ordinal=?",(n,)).fetchone();v=json.loads(body)
            i.need(v["anchor"]["source_sha256"]==source and v["dimensions"]["lyric_melody"]["state"]=="MISSING" and v["dimensions"]["vocal"]["state"]=="MISSING","consumer scope")
            text=raw.decode();i.need(text.startswith(f"# Song {n} — engineering technical candidates\n"),"markdown identity")
            expected=[json.dumps(v["mix_pitch"],sort_keys=True,ensure_ascii=False)]+[json.dumps(a,sort_keys=True,ensure_ascii=False) for a in v["conditional_actions"]]+[json.dumps(f,sort_keys=True,ensure_ascii=False) for d in v["dimensions"].values() for f in d["findings"]]
            from collections import Counter
            i.need(Counter(line for line in text.splitlines() if line.startswith("{"))==Counter(expected),"markdown exact knowledge JSON")
            for finding in v["mix_pitch"]["findings"]:
                ref=finding["evidence"];row=db.execute("SELECT evidence_sha256,body FROM pitch WHERE ordinal=? AND section=?",(n,ref["section"])).fetchone()
                i.need(row is not None and row[0]==ref["receipt_sha256"] and json.loads(row[1])["source_sha256"]==source and json.loads(row[1])["summary"]==finding["observation"]["paired"],"pitch consumer binding")
    finally:db.close();ad.close()
    return dict(source_receipts=receipts,markdown=19,analysis_rows=19,pitch_rows=27,feedback_sha256=BASE,source_sha256=SOURCE,final_access=0,new_audio_calls=0)
def run(w,dest,head):
    i.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh output")
    rb=readback(w)
    z=e.load_pinned(w/"v02-b0-intake-244-b09fc6d2/intake.private.json",e.PIN);g=e.load_pinned(w/"v02-b0-exposure-union-244-5640329e/exposure-union.private.json",p.UNION);part=e.load_pinned(w/"v02-b0-clock-244-951b6e2f/partition-candidate.private.json",p.PART)
    a=e.load_pinned(w/"v02-e01-proposal-244-cced6f88/membership.private.json",prev.E01);b=e.load_pinned(w/"v02-e02-proposal-244-629744b6/membership.private.json",E02)
    v=choose(z,g,part,a,b);dest.mkdir(mode=0o700)
    obj=dict(format="audio-kg-r82-extension-engineering-proposal/1",head=head,batch="E03",seed=SEED,original_partition_sha256=p.PART,intake_sha256=e.PIN,union_sha256=p.UNION,prior_extension_sha256=[prev.E01,E02],prior_feedback_sha256=BASE,scope="PROPOSED_ENGINEERING_ONLY",original100_unchanged=True,work_group="UNVERIFIED",runtime="NOT_ADMITTED",new_audio_calls=0,final_access=0,acceptedClaims=0,**v)
    h=i.write_private(dest/"membership.private.json",obj);i.need(e.load_pinned(dest/"membership.private.json",h)==obj,"membership readback")
    print("E03_PROPOSAL "+json.dumps(dict(proposal_sha256=h,head=head,batch="E03",planned=len(v["members"]),eligible_groups=v["eligible_groups"],geometry=v["geometry"],counts=v["counts"],original100_unchanged=True,prior_extension_excluded=40,work_group="UNVERIFIED",runtime="NOT_ADMITTED",new_audio_calls=0,final_access=0,acceptedClaims=0,r6_readback=rb),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_two_prior_groups(self):
        z,g,part=p.Tests().fixture()
        for n in range(125,165):
            h=i.digest(str(n).encode());gid=i.digest(("group"+str(n)).encode())
            z["rows"].append(dict(source_sha256=h,path="track"+str(n)+".mp3",metadata=dict(tags=dict(title="song"+str(n))),disposition="CANDIDATE_NOT_SELECTED"))
            g["groups"].append(dict(group_id=gid,state="UNVERIFIED_WORK_GROUP",members=[dict(source_sha256=h,group_id=gid,geometry="HISTORICAL_SUPPORTED_METADATA",exact_exposure=False,historical_hint_collision=False)]))
        z["counts"]["distinct_new_content_candidates"]=165
        a=p.choose(z,g,part);a.update(batch="E01",original_partition_sha256=p.PART,scope="PROPOSED_ENGINEERING_ONLY",final_access=0,acceptedClaims=0)
        b=prev.choose(z,g,part,a);b.update(batch="E02",prior_extension_sha256=prev.E01)
        c=choose(z,g,part,a,b);self.assertEqual(len({x["source_sha256"] for r in (a,b,c) for x in r["members"]}),60)
        self.assertEqual(c,choose(z,g,part,a,b))
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3])
