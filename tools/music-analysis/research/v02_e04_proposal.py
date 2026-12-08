"""E04 disjoint cohort using actual R7 terminal receipts, metadata only."""
import pathlib,sys,json,unittest
import v02_extension_proposal as p
import v02_e03_proposal as prev
import v02_exposure_control as e
import v02_local_intake as i
P=pathlib.Path
E03="7e31b642caeb010c9803e86604d3c3b336307dbaa8f620336625aa2a759b91b2"
FEEDBACK="0a32cf9c42c0b9009ae4a4eb332c7043aac8975ece90940d200783f1276ec67c"
READBACK="a1115bbe4b92640981994d3a571f1be7f88cfeed6bf1038e42bfe0e768759beb"
SOURCE="9088ccfac0b092704484fbe3a144eed7603e6d659b04820ca265d2dfb61a8e1e"
SEED="r82-extension-E04-v1"
def choose(z,g,part,a,b,c):
    i.need(prev.choose(z,g,part,a,b)["members"]==c["members"] and c["batch"]=="E03" and c["prior_extension_sha256"]==[prev.prev.E01,prev.E02],"prior E03 membership")
    return p.choose(z,g,part,prior_members=[x["source_sha256"] for r in (a,b,c) for x in r["members"]],seed=SEED)
def inputs(w):
    z=e.load_pinned(w/"v02-b0-intake-244-b09fc6d2/intake.private.json",e.PIN);g=e.load_pinned(w/"v02-b0-exposure-union-244-5640329e/exposure-union.private.json",p.UNION);part=e.load_pinned(w/"v02-b0-clock-244-951b6e2f/partition-candidate.private.json",p.PART)
    a=e.load_pinned(w/"v02-e01-proposal-244-cced6f88/membership.private.json",prev.prev.E01);b=e.load_pinned(w/"v02-e02-proposal-244-629744b6/membership.private.json",prev.E02);c=e.load_pinned(w/"v02-e03-proposal-244-7f64e7aa/membership.private.json",E03)
    return z,g,part,a,b,c
def run(w,dest,head):
    i.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh output")
    root=w/"v02-e03-feedback-244-9e871e49"
    f=e.load_pinned(root/"result.private.json",FEEDBACK);r=e.load_pinned(root/"readback.private.json",READBACK)
    i.need(f["source_receipt"]==r["source_receipt"]==SOURCE and r["feedback_sha256"]==FEEDBACK and f["valid"]==r["valid"]==17 and f["failed"]==r["failed"]==[11,15,16] and r["whole_findings"]==68 and r["markdown"]==17 and f["final_access"]==r["final_access"]==f["acceptedClaims"]==r["acceptedClaims"]==0,"prior R7 actual")
    v=choose(*inputs(w));dest.mkdir(mode=0o700)
    obj=dict(format="audio-kg-r82-extension-engineering-proposal/1",head=head,batch="E04",seed=SEED,original_partition_sha256=p.PART,intake_sha256=e.PIN,union_sha256=p.UNION,prior_extension_sha256=[prev.prev.E01,prev.E02,E03],prior_feedback_sha256=FEEDBACK,prior_readback_sha256=READBACK,scope="PROPOSED_ENGINEERING_ONLY",original100_unchanged=True,work_group="UNVERIFIED",runtime="NOT_ADMITTED",new_audio_calls=0,final_access=0,acceptedClaims=0,**v)
    h=i.write_private(dest/"membership.private.json",obj);i.need(e.load_pinned(dest/"membership.private.json",h)==obj,"membership readback")
    print("E04_PROPOSAL "+json.dumps(dict(proposal_sha256=h,head=head,batch="E04",planned=len(v["members"]),eligible_groups=v["eligible_groups"],geometry=v["geometry"],counts=v["counts"],original100_unchanged=True,prior_extension_excluded=60,work_group="UNVERIFIED",runtime="NOT_ADMITTED",new_audio_calls=0,final_access=0,acceptedClaims=0),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_three_prior_groups(self):
        z,g,part=p.Tests().fixture()
        for n in range(125,185):
            h=i.digest(str(n).encode());gid=i.digest(("group"+str(n)).encode())
            z["rows"].append(dict(source_sha256=h,path="track"+str(n)+".mp3",metadata=dict(tags=dict(title="song"+str(n))),disposition="CANDIDATE_NOT_SELECTED"))
            g["groups"].append(dict(group_id=gid,state="UNVERIFIED_WORK_GROUP",members=[dict(source_sha256=h,group_id=gid,geometry="HISTORICAL_SUPPORTED_METADATA",exact_exposure=False,historical_hint_collision=False)]))
        z["counts"]["distinct_new_content_candidates"]=185
        a=p.choose(z,g,part);a.update(batch="E01",original_partition_sha256=p.PART,scope="PROPOSED_ENGINEERING_ONLY",final_access=0,acceptedClaims=0)
        b=prev.prev.choose(z,g,part,a);b.update(batch="E02",prior_extension_sha256=prev.prev.E01)
        c=prev.choose(z,g,part,a,b);c.update(batch="E03",prior_extension_sha256=[prev.prev.E01,prev.E02])
        d=choose(z,g,part,a,b,c);self.assertEqual(len({x["source_sha256"] for r in (a,b,c,d) for x in r["members"]}),80);self.assertEqual(d,choose(z,g,part,a,b,c))
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3])
