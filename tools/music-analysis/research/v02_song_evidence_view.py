"""Source-bound R3 technical evidence query view; no change to sealed SAP.
Actual retained B3 and whole-song observations, not professional conclusions.
"""
import pathlib,json,sys,sqlite3,unittest,tempfile
import v02_dev_corpus_consumer as corpus
import v02_batch3_feedback as fb
import v02_policy_reference_bridge as bridge
import v02_exposure_control as e
import v02_local_intake as intake
from v02_candidate_fusion import need,validate
P=pathlib.Path
WHOLE_PIN="3284dea47cdac41ed7d8b46aac7432cda87833d553c4962140e5ce28650e7ed3"
WHOLE_HEAD="5f14f7e1949fc598699add7cb55e282d1cf7dc8e"
B3_HEAD="d6fedc30a2434e5016208f27402ab8965f9a8db8"
B3_PIN="160cb36a6710b4eeb705287d1eb1795b53da9f3fe9e8dd20d7eabb8100f465d9"
def bind(anchor,clock,source,rate,lo,hi):
    need(anchor["source_sha256"]==source and clock["sample_rate_hz"]==rate and
         type(lo) is int and type(hi) is int and 0<=lo<hi<=clock["frame_count"],"source/clock binding")
def create(db,members,observed,preds,whole):
    db.executescript("""
PRAGMA foreign_keys=ON;
CREATE TABLE song(ordinal INTEGER PRIMARY KEY,source_sha256 TEXT UNIQUE NOT NULL,build_id TEXT NOT NULL,seal_sha256 TEXT NOT NULL,clock_json TEXT NOT NULL);
CREATE TABLE interval(ordinal INTEGER,section INTEGER,lo INTEGER,hi INTEGER,evidence_sha256 TEXT NOT NULL,source_head TEXT NOT NULL,PRIMARY KEY(ordinal,section),FOREIGN KEY(ordinal) REFERENCES song);
CREATE TABLE harmony(ordinal INTEGER,section INTEGER,route TEXT,labeled_frames INTEGER,rows_json TEXT NOT NULL,PRIMARY KEY(ordinal,section,route),FOREIGN KEY(ordinal,section) REFERENCES interval);
CREATE TABLE structure(ordinal INTEGER,section INTEGER,route TEXT,observation_json TEXT NOT NULL,PRIMARY KEY(ordinal,section,route),FOREIGN KEY(ordinal,section) REFERENCES interval);
CREATE TABLE whole(ordinal INTEGER PRIMARY KEY,evidence_sha256 TEXT NOT NULL,source_head TEXT NOT NULL,result_json TEXT NOT NULL,FOREIGN KEY(ordinal) REFERENCES song);
""")
    with db:
        for n,m in sorted(members.items()):
            a,c=m["anchor"],m["clock"]
            db.execute("INSERT INTO song VALUES(?,?,?,?,?)",(n,a["source_sha256"],a["build_id"],a["seal_sha256"],json.dumps(c,sort_keys=True)))
        need(len(observed)==len(preds) and len({(r["ordinal"],r["section"]) for r in observed})==len(observed),"interval membership")
        for r in observed:
            n,k=r["ordinal"],r["section"];m=members[n];p=preds[(n,k)];lo,hi=p["lo"],p["hi"]
            bind(m["anchor"],m["clock"],r["source_sha256"],r["rate"],lo,hi)
            need(p["source"]==r["source_sha256"] and p["rate"]==r["rate"] and hi-lo==r["frames"] and set(p["predictions"])==set(bridge.ROUTES),"prediction scope")
            N=m["clock"]["frame_count"];L=r["frames"]
            need((lo,hi)==((0,L),((N-L)//2,(N-L)//2+L),(N-L,N))[k],"interval coordinates")
            db.execute("INSERT INTO interval VALUES(?,?,?,?,?,?)",(n,k,lo,hi,r["evidence_sha256"],r["head"]))
            for route,rows in p["predictions"].items():
                validate(rows,lo,hi);count=sum(x["end_frame"]-x["start_frame"] for x in rows if x["label"] is not None)
                if route in r["coverage"]:need(count==r["coverage"][route],"observed coverage readback")
                db.execute("INSERT INTO harmony VALUES(?,?,?,?,?)",(n,k,route,count,json.dumps(rows,sort_keys=True,allow_nan=False)))
            for route,v in r["structures"].items():
                db.execute("INSERT INTO structure VALUES(?,?,?,?)",(n,k,route,json.dumps(v,sort_keys=True)))
        for item in whole:
            r=item["result"];n=r["ordinal"];m=members[n];a=m["anchor"];clock=m["clock"]
            bind(a,clock,r["source_sha256"],r["clock"]["sample_rate_hz"],*r["interval"])
            need(clock==r["clock"] and r["interval"]==[0,clock["frame_count"]] and a["seal_sha256"]==r["prior_seal_sha256"] and r["acceptedClaims"]==0 and r["independent_accuracy"]=="NOT_ASSESSED","whole source seal")
            db.execute("INSERT INTO whole VALUES(?,?,?,?)",(n,WHOLE_PIN,WHOLE_HEAD,json.dumps({key:r[key] for key in ("structures","sequence_diagnostics","temporal_diagnostics","interval")},sort_keys=True,allow_nan=False)))
    need(db.execute("PRAGMA integrity_check").fetchone()==("ok",) and not db.execute("PRAGMA foreign_key_check").fetchall(),"SQLite integrity")
    counts={t:db.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in ("song","interval","harmony","structure","whole")}
    need(counts==dict(song=len(members),interval=len(observed),harmony=9*len(observed),structure=4*len(observed),whole=len(whole)),"row counts")
    return counts
def run(w,dest,head):
    need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh query view")
    entries=corpus.load(w)
    prior=w/"v02-dev-consumption-244-b8c65b24"
    receipt=e.load_pinned(prior/"result.private.json","0bd666bfd54739447287d809779c0d69024b7bdec04fcd0a973ce3872a55f393")
    b=receipt["batches"][2];need(b["delivered"]==18 and b["start"]==41,"consumer scope")
    view=e.load_pinned(prior/"batch-41-query.private.json",b["query_file_sha256"])
    need(view["query_sha256"]==b["query_sha256"],"query receipt")
    by={m["anchor"]["source_sha256"]:m for m in view["members"]}
    members={n:by[entries[n]["anchor"]["source_sha256"]] for n in range(41,61) if n in entries}
    need(len(members)==18 and all(m["anchor"]==entries[n]["anchor"] for n,m in members.items()),"sealed membership")
    p=w/"v02-b3-dev-45-60-resume-244-d6fedc30"
    z=e.load_pinned(p/"result.private.json",B3_PIN);need(z["head"]==B3_HEAD and z["heldout_decodes"]==z["acceptedClaims"]==0,"B3 scope")
    specs=[(w/"v02-b3-dev-41-60-244-0ca321d4/wave-41","0ca321d4302e1e5b02b37862b14fe9e207029e54",41,"35425f3b705d56a13722256eca0d422938b322e68d58e9308faf5057ebe57170","228b2fa2a6240496a706a2c863a20ff78a8b023b68be194d628d93dfd1a82473")]
    specs.extend((p/("wave-"+str(v["ordinals"][0])),B3_HEAD,v["ordinals"][0],v["batch_sha256"],v["candidate"]["result_sha256"]) for v in z["waves"])
    observed=[];items=[]
    for spec in specs:observed+=fb.load_wave(*spec);items+=bridge.load_wave(*spec)
    need(len(observed)==28 and {r["ordinal"] for r in observed if r["section"]==0}==set(members),"B3 completeness")
    preds,budgets=bridge.build(items)
    full=e.load_pinned(w/"v02-r3-temporal-244-5f14f7e1/result.private.json",WHOLE_PIN)
    need(full["head"]==WHOLE_HEAD and full["heldout_decodes"]==full["acceptedClaims"]==0 and [q["result"]["ordinal"] for q in full["rows"]]==[41,45,49,53,57],"whole receipt scope")
    dest.mkdir(mode=0o700);path=dest/"song-evidence.sqlite";db=sqlite3.connect(path)
    try:
        counts=create(db,members,observed,preds,full["rows"])
        rows=[]
        for n in sorted(members):
            ninterval=db.execute("SELECT count(*) FROM interval WHERE ordinal=?",(n,)).fetchone()[0]
            haswhole=db.execute("SELECT count(*) FROM whole WHERE ordinal=?",(n,)).fetchone()[0]
            lines=["# Song D%02d — retained technical candidates"%n,"","Independent accuracy: NOT_ASSESSED. Professional review and creative recommendations: MISSING.","","## Harmony (native frames; candidate coverage only)","","| Section | Route | Labeled frames | Total frames |","|---|---|---:|---:|"]
            for s,r,l,t in db.execute("SELECT h.section,h.route,h.labeled_frames,i.hi-i.lo FROM harmony h JOIN interval i USING(ordinal,section) WHERE h.ordinal=? ORDER BY h.section,h.route",(n,)):lines.append(f"| {s} | {r} | {l} | {t} |")
            lines+=["","## Structure",f"Excerpt routes: {4*ninterval}. Full-song diagnostic: {'available' if haswhole else 'missing'}.","See source-bound SQLite structure and whole tables. Candidate evidence is not verified song section or musical truth.","","## Provenance","Exact sealed SAP anchor and source receipt pins: see SQLite song/interval/whole tables.","Derived view only; no canonical SAP update."]
            pathmd=dest/("D%02d.md"%n)
            pathmd.write_text("\n".join(lines)+"\n",encoding="utf-8");pathmd.chmod(0o600)
            rows.append(dict(ordinal=n,intervals=ninterval,whole=bool(haswhole),markdown_sha256=intake.file_sha(pathmd)))
    finally:db.close()
    path.chmod(0o600)
    obj=dict(format="audio-kg-r82-song-evidence-view/1",head=head,source_consumer_receipt="0bd666bfd54739447287d809779c0d69024b7bdec04fcd0a973ce3872a55f393",whole_receipt=WHOLE_PIN,counts=counts,rows=rows,budgets=budgets,sqlite_sha256=intake.file_sha(path),planned=20,valid=18,failed=[46,47],scope="derived source-local candidate view, not canonical SAP",independent_accuracy="NOT_ASSESSED",professional_review="MISSING",acceptedClaims=0,new_audio_calls=0,heldout_access=0)
    pin=intake.write_private(dest/"result.private.json",obj)
    print("SONG_EVIDENCE "+json.dumps(dict(result_sha256=pin,**obj),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_binding(self):
        a={"source_sha256":"x"};c={"sample_rate_hz":1,"frame_count":20}
        bind(a,c,"x",1,0,20)
        for s,r,l,h in [("y",1,0,20),("x",2,0,20),("x",1,0,21)]:
            with self.assertRaises(ValueError):bind(a,c,s,r,l,h)
    def test_create(self):
        a=dict(source_sha256="x",build_id="b",seal_sha256="s")
        c=dict(sample_rate_hz=1,frame_count=20,source_channels=1)
        rows=[dict(start_frame=0,end_frame=20,label=[0,"maj"])]
        p={(41,0):dict(source="x",rate=1,lo=0,hi=20,predictions={r:rows for r in bridge.ROUTES})}
        r=dict(ordinal=41,section=0,source_sha256="x",rate=1,frames=20,evidence_sha256="p",head="h",coverage={r:20 for r in bridge.BASE},structures={r:{} for r in fb.STRUCT})
        db=sqlite3.connect(":memory:")
        try:self.assertEqual(create(db,{41:dict(anchor=a,clock=c)},[r],p,[]),dict(song=1,interval=1,harmony=9,structure=4,whole=0))
        finally:db.close()
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3])
