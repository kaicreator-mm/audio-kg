"""E06 disjoint next20. Verify previous actual receipts before metadata-only selection."""
import pathlib,sys,json,unittest
import v02_extension_proposal as p
import v02_e05_proposal as prev
import v02_exposure_control as e
import v02_local_intake as i
P=pathlib.Path
E05="89b4ab205ebd3a03d6e8976ef2e3d2e6e4c77ef6f11c6537a6a1d3cdb62a4751"
FEEDBACK="e0d0da5095bf4f4d5985b7d97b0c7a158c3f030048cc576eeb9f4fdef238af98"
READBACK="4b81739016f46e5ccd23dcc1292011ccf0dea1627a405c0a8561d9ef1da77c17"
SOURCE="321d21275fa9f62af9ab358cb36e4448d9992a0b29030da355aa1e644113dccd"
SEED="r82-extension-E06-v1"
def inputs(w):
    return (*prev.inputs(w),e.load_pinned(w/"v02-e05-proposal-244-74fb43a7/membership.private.json",E05))
def choose(z,g,part,*prior):
    i.need(len(prior)==5 and all(r["batch"]=="E%02d"%(j+1) for j,r in enumerate(prior)),"prior cohort count")
    i.need(prev.choose(z,g,part,*prior[:-1])["members"]==prior[-1]["members"] and prior[-1]["prior_extension_sha256"]==[prev.prev.prev.prev.E01,prev.prev.prev.E02,prev.prev.E03,prev.E04],"prior E05")
    return p.choose(z,g,part,prior_members=[x["source_sha256"] for r in prior for x in r["members"]],seed=SEED)
def run(w,dest,head):
    i.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh output")
    root=w/"v02-e05-feedback-244-fc829dad"
    f=e.load_pinned(root/"result.private.json",FEEDBACK);r=e.load_pinned(root/"readback.private.json",READBACK)
    i.need(f["source_receipt"]==r["source_receipt"]==SOURCE and r["feedback_sha256"]==FEEDBACK and f["valid"]==r["valid"]==19 and f["failed"]==r["failed"]==[4] and r["tonal_findings"]==19 and r["markdown"]==19 and f["final_access"]==r["final_access"]==f["acceptedClaims"]==r["acceptedClaims"]==0,"actual R9")
    v=choose(*inputs(w));dest.mkdir(mode=0o700)
    obj=dict(format="audio-kg-r82-extension-engineering-proposal/1",head=head,batch="E06",seed=SEED,original_partition_sha256=p.PART,intake_sha256=e.PIN,union_sha256=p.UNION,prior_extension_sha256=[prev.prev.prev.prev.E01,prev.prev.prev.E02,prev.prev.E03,prev.E04,E05],prior_feedback_sha256=FEEDBACK,prior_readback_sha256=READBACK,scope="PROPOSED_ENGINEERING_ONLY",original100_unchanged=True,work_group="UNVERIFIED",runtime="NOT_ADMITTED",new_audio_calls=0,final_access=0,acceptedClaims=0,**v)
    h=i.write_private(dest/"membership.private.json",obj);i.need(e.load_pinned(dest/"membership.private.json",h)==obj,"membership readback")
    print("E06_PROPOSAL "+json.dumps(dict(proposal_sha256=h,head=head,batch="E06",planned=len(v["members"]),eligible_groups=v["eligible_groups"],remaining_after_selection=v["eligible_groups"]-len(v["members"]),geometry=v["geometry"],counts=v["counts"],original100_unchanged=True,prior_extension_excluded=100,work_group="UNVERIFIED",runtime="NOT_ADMITTED",new_audio_calls=0,final_access=0,acceptedClaims=0),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_five_prior(self):
        z,g,part=p.Tests().fixture()
        for n in range(125,225):
            h=i.digest(str(n).encode());gid=i.digest(("group"+str(n)).encode())
            z["rows"].append(dict(source_sha256=h,path="track"+str(n)+".mp3",metadata=dict(tags=dict(title="song"+str(n))),disposition="CANDIDATE_NOT_SELECTED"))
            g["groups"].append(dict(group_id=gid,state="UNVERIFIED_WORK_GROUP",members=[dict(source_sha256=h,group_id=gid,geometry="HISTORICAL_SUPPORTED_METADATA",exact_exposure=False,historical_hint_collision=False)]))
        z["counts"]["distinct_new_content_candidates"]=225
        a=p.choose(z,g,part);a.update(batch="E01",original_partition_sha256=p.PART,scope="PROPOSED_ENGINEERING_ONLY",final_access=0,acceptedClaims=0)
        b=prev.prev.prev.prev.choose(z,g,part,a);b.update(batch="E02",prior_extension_sha256=prev.prev.prev.prev.E01)
        c=prev.prev.prev.choose(z,g,part,a,b);c.update(batch="E03",prior_extension_sha256=[prev.prev.prev.prev.E01,prev.prev.prev.E02])
        d=prev.prev.choose(z,g,part,a,b,c);d.update(batch="E04",prior_extension_sha256=[prev.prev.prev.prev.E01,prev.prev.prev.E02,prev.prev.E03])
        q=prev.choose(z,g,part,a,b,c,d);q.update(batch="E05",prior_extension_sha256=[prev.prev.prev.prev.E01,prev.prev.prev.E02,prev.prev.E03,prev.E04])
        u=choose(z,g,part,a,b,c,d,q);self.assertEqual(len({x["source_sha256"] for r in (a,b,c,d,q,u) for x in r["members"]}),120);self.assertEqual(u,choose(z,g,part,a,b,c,d,q))
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3])
