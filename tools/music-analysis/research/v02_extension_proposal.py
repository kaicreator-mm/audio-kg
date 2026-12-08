"""Propose next 20 engineering sources from existing pinned metadata, no audio access.
Never consumes original final members or changes the original 100 denominator.
"""
import pathlib,sys,collections,unittest,json
import v02_local_intake as i
import v02_exposure_control as e
P=pathlib.Path
PART="ac225b689df822f5cb5a63c2ebdab9953f6c185dcad919d6d5b7a4502d21ba68"
UNION="186fbb5bb59823cec109bbc960fa7a98b0596861b9b45613f57101cbc6c34221"
B4="959a709faaccebfdd427d2276f79e91d186cf3fc42fdd932af9fd83bf549b04c"
R4="d784d8ead15fa1a58de627f10cf88765d5377260b641aa2a9c15f1a8641bc3fe"
SEED="r82-extension-E01-v1"
def choose(z,g,p,*,count=20,prior_members=(),seed=SEED):
    i.need(type(count) is int and count==20,"one engineering batch")
    old=p["dev"]+p["iteration_candidate"]+p["locked_final_candidate"]
    i.need(len(p["dev"])==60 and len(p["iteration_candidate"])==len(p["locked_final_candidate"])==20 and len(set(old))==100,"original partition")
    rows={r["source_sha256"]:r for r in e.source_rows(z)}
    grouped={}
    for a in g["groups"]:
        for r in a["members"]:
            h=r["source_sha256"];i.need(h not in grouped and h in rows and r["group_id"]==a["group_id"],"group inventory")
            grouped[h]=a
    i.need(set(grouped)==set(rows) and all(h in grouped for h in old),"group completeness")
    i.need(all(p["group_ids"][h]==grouped[h]["group_id"] for h in old),"original group pin")
    used={grouped[h]["group_id"] for h in old};i.need(len(used)==100,"original hint groups")
    prior=list(prior_members)
    i.need(len(prior)==len(set(prior)) and len(prior)%20==0 and all(h in grouped for h in prior) and not set(prior)&set(old),"prior extension membership")
    prior_groups={grouped[h]["group_id"] for h in prior}
    i.need(len(prior_groups)==len(prior) and not prior_groups&used,"prior extension group isolation")
    used.update(prior_groups)
    history=set(g["historical_hints"])
    blocked=history|set(old)|set(prior)
    # Also exclude all hints associated with the original100 or historical inventory.
    hints=set().union(*(set(e.hints(rows[h])) for h in old+prior),*(set(x) for x in g["historical_hints"].values()))
    choices=[];counts=collections.Counter()
    for a in g["groups"]:
        if a["group_id"] in used or a["state"]!="UNVERIFIED_WORK_GROUP":
            counts["excluded_group"]+=1;continue
        options=[]
        for r in a["members"]:
            h=r["source_sha256"]
            if h in blocked or r["exact_exposure"] or r["historical_hint_collision"] or hints.intersection(e.hints(rows[h])):
                counts["excluded_member"]+=1;continue
            options.append(r)
        if options:
            choices.append(min(options,key=lambda r:i.digest((seed+":member:"+r["source_sha256"]).encode())))
    choices.sort(key=lambda r:i.digest((seed+":order:"+r["source_sha256"]).encode()))
    i.need(len(choices)>=count,"new non-original candidate shortfall")
    # Keep geometry diversity in original deterministic ordering; no quality-based selection.
    chosen=choices[:count];ids=[r["source_sha256"] for r in chosen]
    i.need(len(set(ids))==count and not set(ids)&blocked and len({r["group_id"] for r in chosen})==count,"new membership")
    return dict(members=[dict(ordinal=n,source_sha256=r["source_sha256"],group_id=r["group_id"],geometry=r["geometry"]) for n,r in enumerate(chosen,1)],eligible_groups=len(choices),counts=dict(counts),geometry=dict(collections.Counter(r["geometry"] for r in chosen)))
def run(w,dest,head):
    i.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh output")
    z=e.load_pinned(w/"v02-b0-intake-244-b09fc6d2/intake.private.json",e.PIN)
    g=e.load_pinned(w/"v02-b0-exposure-union-244-5640329e/exposure-union.private.json",UNION)
    p=e.load_pinned(w/"v02-b0-clock-244-951b6e2f/partition-candidate.private.json",PART)
    b=e.load_pinned(w/"v02-b4-engineering-244-92a34487/result.private.json",B4)
    r=e.load_pinned(w/"v02-r4-gap-244-91aa8acb/result.private.json",R4)
    i.need(g["intake_sha256"]==e.PIN and b["partition_sha256"]==PART and b["planned"]==20 and b["final_access"]==r["final_access"]==0 and r["source_receipt"]==B4 and r["actual_intervals"]==30 and r["acceptedClaims"]==0,"prior pins")
    a=choose(z,g,p)
    dest.mkdir(mode=0o700)
    obj=dict(format="audio-kg-r82-extension-engineering-proposal/1",head=head,batch="E01",seed=SEED,original_partition_sha256=PART,intake_sha256=e.PIN,union_sha256=UNION,prior_r4_sha256=R4,scope="PROPOSED_ENGINEERING_ONLY",original100_unchanged=True,work_group="UNVERIFIED",runtime="NOT_ADMITTED",new_audio_calls=0,final_access=0,acceptedClaims=0,**a)
    h=i.write_private(dest/"membership.private.json",obj)
    i.need(e.load_pinned(dest/"membership.private.json",h)==obj,"private readback")
    print("E01_PROPOSAL "+json.dumps(dict(proposal_sha256=h,head=head,batch="E01",planned=len(a["members"]),eligible_groups=a["eligible_groups"],geometry=a["geometry"],counts=a["counts"],original100_unchanged=True,work_group="UNVERIFIED",runtime="NOT_ADMITTED",new_audio_calls=0,final_access=0,acceptedClaims=0),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def fixture(self):
        rows=[];groups=[];ids=[]
        for n in range(125):
            h=i.digest(str(n).encode());g=i.digest(("group"+str(n)).encode());ids.append(h)
            rows.append(dict(source_sha256=h,path="track"+str(n)+".mp3",metadata=dict(tags=dict(title="song"+str(n))),disposition="CANDIDATE_NOT_SELECTED"))
            groups.append(dict(group_id=g,state="UNVERIFIED_WORK_GROUP",members=[dict(source_sha256=h,group_id=g,geometry="HISTORICAL_SUPPORTED_METADATA",exact_exposure=False,historical_hint_collision=False)]))
        return dict(rows=rows,counts=dict(distinct_new_content_candidates=len(rows))),dict(groups=groups,historical_hints={}),dict(dev=ids[:60],iteration_candidate=ids[60:80],locked_final_candidate=ids[80:100],group_ids={h:groups[n]["group_id"] for n,h in enumerate(ids[:100])})
    def test_determinism_and_isolation(self):
        z,g,p=self.fixture();a=choose(z,g,p)
        self.assertEqual(a,choose(z,g,p));self.assertEqual(len(a["members"]),20);self.assertFalse(set(x["source_sha256"] for x in a["members"])&set(p["dev"]+p["iteration_candidate"]+p["locked_final_candidate"]))
    def test_shortfall(self):
        z,g,p=self.fixture()
        for a in g["groups"][100:106]:a["state"]="EXPOSURE_LINK_OR_HINT"
        with self.assertRaises(ValueError):choose(z,g,p)
    def test_hint_exclusion(self):
        z,g,p=self.fixture();z["rows"][100]["metadata"]["tags"]["title"]=z["rows"][80]["metadata"]["tags"]["title"]
        a=choose(z,g,p);self.assertEqual(a["eligible_groups"],24);self.assertNotIn(z["rows"][100]["source_sha256"],[x["source_sha256"] for x in a["members"]])
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3])
