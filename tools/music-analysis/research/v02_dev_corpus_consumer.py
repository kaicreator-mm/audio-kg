"""Actual 60-source development corpus consumption, no fresh media or decode.

Read pinned prior receipts; use the existing K02 bounded query/library.
Preserve fixed 20-source batch denominators, including strict decode failures.
"""
import pathlib,sys,json,collections,time,unittest
import sap
import k02_corpus_consume as k
import k02_library as lib
import v02_exposure_control as e
import v02_local_intake as i
P=pathlib.Path
PART="ac225b689df822f5cb5a63c2ebdab9953f6c185dcad919d6d5b7a4502d21ba68"
RUNS=(
 ("v02-b1-dev-5-12-244-4a9d3bf0","869daa8a633b2a0e582df5bf503a46f2d00a26b06518997d7412685fedfcb4c8"),
 ("v02-b1-dev-13-20-244-330beeac","2eb66cd9f3faecf1113552d0b83feae0a91dd53e8aa32bb081e91f0120e81377"),
 ("v02-b2-dev-21-24-244-4f2670be","8ea90698a863834248e7765ba73bf3fe62d4104e1a32c7e4e93017f6ba856a12"),
 ("v02-b2-dev-25-40-244-5d23861b","3f63620d545b59e6a65c35068a13957d97e3e5d70cc45dc1e6edb676760dd8f5"),
 ("v02-b3-dev-45-60-resume-244-d6fedc30","160cb36a6710b4eeb705287d1eb1795b53da9f3fe9e8dd20d7eabb8100f465d9"))
FAIL=(46,47)
need=sap.need
def load(w):
    part=e.load_pinned(w/"v02-b0-clock-244-951b6e2f/partition-candidate.private.json",PART)
    dev=part["dev"];need(len(dev)==60 and len(set(dev+part["iteration_candidate"]+part["locked_final_candidate"]))==100,"partition")
    specs=[(w/"v02-b1-canary-244-e740c2fe","ee2c57990810496cf26d1c0cbff96b5e4af64944aa5e971d49503e4cee4653ef",list(range(1,5)))]
    for name,pin in RUNS:
        root=w/name;z=e.load_pinned(root/"result.private.json",pin)
        need(z["acceptedClaims"]==z["heldout_decodes"]==0,"development run scope")
        for wave in z["waves"]:
            ns=wave["ordinals"];specs.append((root/("wave-"+str(ns[0])),wave["batch_sha256"],ns))
        if name==RUNS[-1][0]:
            need([r["ordinal"] for r in z["failed_sources"]]==list(FAIL),"failed cohort")
    specs.append((w/"v02-b3-dev-41-60-244-0ca321d4/wave-41","35425f3b705d56a13722256eca0d422938b322e68d58e9308faf5057ebe57170",list(range(41,45))))
    need(len(specs)==15,"all native batch receipts")
    entries={}
    for root,pin,ns in specs:
        z=e.load_pinned(root/"batch-result.json",pin)
        need(z["acceptedClaims"]==0 and z["actual_calls"]==2*len(ns) and len(z["rows"])==len(ns),"native receipt scope")
        for n,r in zip(ns,z["rows"]):
            s=r["source_sha256"];need(1<=n<=60 and n not in FAIL and s==dev[n-1] and n not in entries,"exact development member")
            a={key:r["seal"][key] for key in ("source_sha256","build_id","seal_sha256")}
            need(a["source_sha256"]==s and all(sap.pin(v) for v in a.values()),"sealed source")
            entries[n]=dict(anchor=a,root=root/("delivery-"+s)/"published",batch_sha256=pin)
    need(set(entries)==set(range(1,61))-set(FAIL),"development completeness")
    return entries
def summarize(view,library,planned):
    need(library["query_sha256"]==view["query_sha256"],"library query identity")
    members=view["members"];sources={m["anchor"]["source_sha256"] for m in members}
    need(len(sources)==len(members)<=planned,"member denominator")
    professional=view["professional"]
    need(len(professional)==len(members) and {p["anchor"]["source_sha256"] for p in professional}==sources,"professional scope")
    dimensions=collections.defaultdict(collections.Counter)
    for p in professional:
        need(len(p["dimensions"])==11,"professional dimensions")
        for d,v in p["dimensions"].items():dimensions[d][v["value"]["state"]]+=1
    kinds={kind:dict(records=len(rows),sources=len({r["source_sha256"] for r in rows}),states=dict(collections.Counter(r["state"] for r in rows))) for kind,rows in view["records_by_kind"].items()}
    need(sum(v["records"] for v in kinds.values())==sum(m["knowledge_records"] for m in members),"record denominator")
    for p in view["patterns"]:
        a,b,c=(set(p[x]) for x in ("supporting_sources","other_typed_observed_sources","unassessed_sources"))
        need(not(a&b or a&c or b&c) and a|b|c==sources and p["denominator"]==len(sources),"pattern denominator")
    return dict(planned=planned,delivered=len(members),missing=planned-len(members),query_sha256=view["query_sha256"],library_sha256=library["library_sha256"],knowledge_records=sum(v["records"] for v in kinds.values()),records_by_kind=kinds,professional_dimension_states={d:dict(v) for d,v in sorted(dimensions.items())},transition_patterns=len(view["patterns"]),shared_transition_patterns=sum(len(p["supporting_sources"])>1 for p in view["patterns"]),creative_patterns=len(library["creative_patterns"]),plans=sum(len(p["plans"]) for p in professional),work_family="NOT_ASSESSED",independent_accuracy="NOT_ASSESSED",playback="REFERENCES_ONLY_NOT_NEW_RENDER",acceptedClaims=0)
def run(w,dest,head):
    need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh consumption")
    entries=load(w);dest.mkdir(mode=0o700)
    rows=[]
    for start in (1,21,41):
        ns=[n for n in range(start,start+20) if n in entries]
        by={entries[n]["anchor"]["source_sha256"]:entries[n] for n in ns}
        def auth(s,b,h):
            a=by.get(s);return a is not None and a["anchor"]==dict(source_sha256=s,build_id=b,seal_sha256=h)
        def root(a):
            need(auth(a["source_sha256"],a["build_id"],a["seal_sha256"]),"current source authority")
            return by[a["source_sha256"]]["root"]
        anchors=[entries[n]["anchor"] for n in ns]
        t=time.monotonic()
        view=k.query(root,anchors,authorize=auth);library=lib.library(root,anchors,authorize=auth)
        result=summarize(view,library,20)
        # Keep source-specific query and library bytes local; no new product seal.
        vp=i.write_private(dest/("batch-%02d-query.private.json"%start),view)
        lp=i.write_private(dest/("batch-%02d-library.private.json"%start),library)
        need(e.load_pinned(dest/("batch-%02d-query.private.json"%start),vp)==view and e.load_pinned(dest/("batch-%02d-library.private.json"%start),lp)==library,"private readback")
        rows.append(dict(start=start,failed=[n for n in FAIL if start<=n<start+20],query_file_sha256=vp,library_file_sha256=lp,elapsed_seconds=time.monotonic()-t,**result))
        print("CORPUS_BATCH_DONE",start,len(ns),result["knowledge_records"],flush=True)
    obj=dict(format="audio-kg-r82-dev-consumption/1",head=head,partition_sha256=PART,planned=60,delivered=58,failed=list(FAIL),batches=rows,scope="three separate bounded K02 views; not global cross-batch pattern count",new_dsp=0,new_source_decodes=0,heldout_access=0,acceptedClaims=0)
    h=i.write_private(dest/"result.private.json",obj)
    print("CORPUS_RESULT "+json.dumps(dict(result_sha256=h,**obj),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_denominator(self):
        a=dict(anchor=dict(source_sha256="a"),knowledge_records=1)
        v=dict(members=[a],query_sha256="q",professional=[dict(anchor=a["anchor"],dimensions={str(n):dict(value=dict(state="MISSING")) for n in range(11)},plans=[])],records_by_kind=dict(mix_reference=[dict(source_sha256="a",state="MEASURED_SCOPE")]),patterns=[])
        l=dict(query_sha256="q",library_sha256="l",creative_patterns=[])
        z=summarize(v,l,20);self.assertEqual((z["planned"],z["delivered"],z["missing"],z["knowledge_records"]),(20,1,19,1))
        with self.assertRaises(ValueError):summarize(v,dict(l,query_sha256="bad"),20)
        v["members"][0]["knowledge_records"]=2
        with self.assertRaises(ValueError):summarize(v,l,20)
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3])
