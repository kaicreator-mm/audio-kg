"""Bounded evidence-linked song analysis. No inferred musical truth or creative grant."""
import collections,hashlib,json,pathlib,sqlite3,sys,unittest,tempfile
P=pathlib.Path
PIN="9feeefa90476c00ebfffc7e7c73bba41dd168e3d419091aac72dab1efd83cb32"
RECEIPT="e16e9ffee21e8a1546c2275182bcb41fcc2afe6cfbab1a2902ea68af63fab28c"
DIMENSIONS=("composition","harmony","rhythm","lyrics","lyric_melody","vocal","arrangement","structure","production","style","overall")
def need(ok,msg):
    if not ok:raise ValueError(msg)
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def encode(v):return json.dumps(v,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
def write(p,v):
    with p.open("xb") as f:f.write(encode(v))
    p.chmod(0o600)
    return digest(p)
def harmony(rows,lo,hi):
    at=lo;counts=collections.Counter();labels=collections.Counter();examples=[]
    for q in rows:
        a,b,s,v=(q[k] for k in ("start_frame","end_frame","state","label"))
        need(type(a) is int and type(b) is int and a==at and a<b<=hi and s in ("ABSTAIN","CONFLICT","CROSS_FAMILY_AGREEMENT","SINGLE_FAMILY_CANDIDATE"),"row geometry/state")
        need((v is None)==(s in ("ABSTAIN","CONFLICT")),"label state")
        counts[s]+=b-a;at=b
        if v is not None:
            need(isinstance(v,list) and len(v)==2 and type(v[0]) is int and 0<=v[0]<12 and v[1] in ("maj","min"),"label vocabulary")
            labels[tuple(v)]+=b-a
            if s=="CROSS_FAMILY_AGREEMENT":examples.append(dict(interval=[a,b],label=v))
    need(at==hi and hi>lo,"complete interval")
    return dict(frames=hi-lo,states=dict(counts),candidate_labels=[dict(label=list(k),frames=n) for k,n in sorted(labels.items(),key=lambda z:(-z[1],z[0]))],agreement_examples=sorted(examples,key=lambda x:(-(x["interval"][1]-x["interval"][0]),x["interval"][0]))[:3])
def project(db,n,*,route="raw_fusion"):
    need(route in ("raw_fusion","gap_all"),"technical candidate route")
    a=db.execute("SELECT source_sha256,build_id,seal_sha256,clock_json FROM song WHERE ordinal=?",(n,)).fetchone()
    need(a is not None,"song anchor")
    clock=json.loads(a[3]);rate=clock["sample_rate_hz"]
    dimensions={d:dict(state="MISSING",findings=[]) for d in DIMENSIONS};actions=[]
    for k,lo,hi,pin,raw in db.execute("SELECT i.section,i.lo,i.hi,i.evidence_sha256,h.rows_json FROM interval i JOIN harmony h USING(ordinal,section) WHERE i.ordinal=? AND h.route=? ORDER BY i.section",(n,route)):
        need(0<=lo<hi<=clock["frame_count"] and hi-lo==20*rate,"native interval")
        v=harmony(json.loads(raw),lo,hi);ref=dict(table="harmony",ordinal=n,section=k,route=route,receipt_sha256=pin)
        dimensions["harmony"]["findings"].append(dict(state="CANDIDATE_TECHNICAL",interval=[lo,hi],evidence=ref,observation=v,limits="major/minor candidate vocabulary only; no key, function or correctness inferred"))
        if v["agreement_examples"]:
            actions.append(dict(kind="CHORD_CHECK_FOR_ARRANGEMENT",state="CONDITIONAL_NOT_QUALIFIED",evidence=ref,interval=v["agreement_examples"][0]["interval"],candidate_label=v["agreement_examples"][0]["label"],instruction="Verify this candidate chord by listening before using it as an arrangement anchor. Do not infer key or transpose a full song from this excerpt."))
        if v["states"].get("CONFLICT",0) or v["states"].get("ABSTAIN",0):
            actions.append(dict(kind="RESOLVE_HARMONY_BEFORE_REUSE",state="CONDITIONAL_NOT_QUALIFIED",evidence=ref,interval=[lo,hi],instruction="Resolve conflicting or missing chord candidates before reharmonization; do not fill gaps with invented labels."))
    need(bool(dimensions["harmony"]["findings"]),"first-scope harmony required")
    dimensions["harmony"]["state"]="CANDIDATE_TECHNICAL"
    whole=db.execute("SELECT evidence_sha256,result_json FROM whole WHERE ordinal=?",(n,)).fetchone()
    if whole:
        z=json.loads(whole[1]);need(z["interval"]==[0,clock["frame_count"]],"whole scope")
        for route in ("raw_cqt","raw_stft"):
            v=z["temporal_diagnostics"][route]["temporal"]
            candidates=v["sequence_candidates"]
            ref=dict(table="whole",ordinal=n,receipt_sha256=whole[0],route=route)
            dimensions["structure"]["findings"].append(dict(state="CANDIDATE_TECHNICAL",interval=z["interval"],evidence=ref,observation=dict(sequence_candidates_total=v["sequence_candidates_total"],high_pair_fraction=v["high_pair_fraction"],examples=candidates[:3]),limits="repeated harmonic sequence candidate, not verified chorus or section label"))
            if candidates:
                q=candidates[0];actions.append(dict(kind="COMPARE_REPEAT_FOR_ARRANGEMENT",state="CONDITIONAL_NOT_QUALIFIED",evidence=ref,intervals=[q["a"],q["b"]],instruction="Listen to these candidate repeated passages and compare melody, lyrics and instrumentation before adapting a repeated section."))
        dimensions["structure"]["state"]="CANDIDATE_TECHNICAL"
    return dict(ordinal=n,anchor=dict(zip(("source_sha256","build_id","seal_sha256"),a[:3])),clock=clock,dimensions=dimensions,conditional_actions=actions,professional_review="MISSING",independent_accuracy="NOT_ASSESSED",creative_execution="BLOCKED_UNQUALIFIED",acceptedClaims=0)
def run(w,dest,head):
    need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh output")
    src=w/"v02-song-evidence-244-c8aa8712";f=src/"song-evidence.sqlite";r=src/"result.private.json"
    need(digest(f)==PIN and digest(r)==RECEIPT,"exact input receipt")
    prior=json.loads(r.read_bytes());need(prior["sqlite_sha256"]==PIN and prior["valid"]==18 and prior["heldout_access"]==prior["acceptedClaims"]==0,"source scope")
    db=sqlite3.connect(f.resolve().as_uri()+"?mode=ro",uri=True)
    dest.mkdir(mode=0o700)
    out=sqlite3.connect(dest/"analysis.sqlite")
    try:
        need(db.execute("PRAGMA integrity_check").fetchone()==("ok",) and not db.execute("PRAGMA foreign_key_check").fetchall(),"input integrity")
        ns=[n for n, in db.execute("SELECT ordinal FROM song ORDER BY ordinal")];need(ns==[n for n in range(41,61) if n not in (46,47)],"fixed cohort")
        out.execute("CREATE TABLE analysis(ordinal INTEGER PRIMARY KEY,source_sha256 TEXT NOT NULL UNIQUE,body TEXT NOT NULL)")
        stats=[]
        with out:
            for n in ns:
                v=project(db,n);out.execute("INSERT INTO analysis VALUES(?,?,?)",(n,v["anchor"]["source_sha256"],encode(v).decode()))
                lines=[f"# D{n:02d} — technical analysis candidates","", "Independent accuracy NOT_ASSESSED; professional review MISSING.",""]
                for d,z in v["dimensions"].items():
                    lines.extend([f"## {d} — {z['state']}",""])
                    for finding in z["findings"]:lines.extend([json.dumps(finding,ensure_ascii=False,sort_keys=True),""])
                lines.extend(["## Conditional arrangement preparation",""])
                for action in v["conditional_actions"]:lines.extend([json.dumps(action,ensure_ascii=False,sort_keys=True),""])
                md=dest/f"D{n:02d}.md"
                with md.open("x",encoding="utf-8") as h:h.write("\n".join(lines)+"\n")
                md.chmod(0o600)
                need(json.loads(out.execute("SELECT body FROM analysis WHERE ordinal=?",(n,)).fetchone()[0])==v,"analysis readback")
                stats.append(dict(ordinal=n,findings=sum(len(x["findings"]) for x in v["dimensions"].values()),dimensions=sum(x["state"]!="MISSING" for x in v["dimensions"].values()),conditional_actions=len(v["conditional_actions"]),markdown_sha256=digest(md)))
        need(out.execute("PRAGMA integrity_check").fetchone()==("ok",),"output integrity")
    finally:out.close();db.close()
    need(digest(f)==PIN and digest(r)==RECEIPT,"unchanged source")
    path=dest/"analysis.sqlite";path.chmod(0o600)
    z=dict(format="audio-kg-r82-technical-analysis/1",head=head,source_receipt=RECEIPT,sqlite_sha256=digest(path),rows=stats,planned=20,valid=18,failed=[46,47],professional_review="MISSING",independent_accuracy="NOT_ASSESSED",acceptedClaims=0,heldout_access=0,new_audio_calls=0)
    h=write(dest/"result.private.json",z);print("TECHNICAL_ANALYSIS "+json.dumps(dict(result_sha256=h,**z),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_candidates(self):
        r=[dict(start_frame=0,end_frame=10,state="CROSS_FAMILY_AGREEMENT",label=[0,"maj"]),dict(start_frame=10,end_frame=20,state="CONFLICT",label=None)]
        z=harmony(r,0,20);self.assertEqual(z["states"],{"CROSS_FAMILY_AGREEMENT":10,"CONFLICT":10});self.assertEqual(z["agreement_examples"][0]["interval"],[0,10])
    def test_invalid(self):
        for r in ([],[dict(start_frame=1,end_frame=20,state="ABSTAIN",label=None)],[dict(start_frame=0,end_frame=20,state="CONFLICT",label=[0,"maj"])]):
            with self.assertRaises(ValueError):harmony(r,0,20)
    def test_unknown(self):
        z=harmony([dict(start_frame=0,end_frame=20,state="ABSTAIN",label=None)],0,20);self.assertEqual(z["candidate_labels"],[]);self.assertEqual(z["agreement_examples"],[])
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3])
