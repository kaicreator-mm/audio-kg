"""E02 metadata-only next20 proposal, excludes all original and prior extension members."""
import pathlib,sys,json,unittest
import v02_extension_proposal as p
import v02_exposure_control as e
import v02_local_intake as i
P=pathlib.Path
E01="833de103460e602d7751641bb46b67d9be50609a4d3315a018939644e89dcefc"
R5="02175b287d125dc6f482c78173236189f7e729f42d516ff53140e6f77f133776"
BASE="1c59534d3f73e9a6d4bebbca6d91e759d956b0768a3606ac658d9536f555cd1c"
SEED="r82-extension-E02-v1"
def choose(z,g,part,prior):
    i.need(prior["batch"]=="E01" and prior["original_partition_sha256"]==p.PART and prior["scope"]=="PROPOSED_ENGINEERING_ONLY" and prior["final_access"]==prior["acceptedClaims"]==0 and p.choose(z,g,part)["members"]==prior["members"],"reproduced prior E01")
    return p.choose(z,g,part,prior_members=[r["source_sha256"] for r in prior["members"]],seed=SEED)
def run(w,dest,head):
    i.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh output")
    z=e.load_pinned(w/"v02-b0-intake-244-b09fc6d2/intake.private.json",e.PIN)
    g=e.load_pinned(w/"v02-b0-exposure-union-244-5640329e/exposure-union.private.json",p.UNION)
    part=e.load_pinned(w/"v02-b0-clock-244-951b6e2f/partition-candidate.private.json",p.PART)
    prior=e.load_pinned(w/"v02-e01-proposal-244-cced6f88/membership.private.json",E01)
    r=e.load_pinned(w/"v02-e01-r5-pulse-244-b1892b7a/result.private.json",R5)
    b=e.load_pinned(w/"v02-e01-feedback-244-55d079d7/result.private.json",BASE)
    i.need(g["intake_sha256"]==e.PIN and r["baseline_receipt"]==BASE and r["source_receipt"]==b["source_receipt"] and r["valid"]==b["valid"]==20 and r["intervals"]==30 and r["final_access"]==b["final_access"]==r["acceptedClaims"]==0,"prior actual receipts")
    a=choose(z,g,part,prior)
    dest.mkdir(mode=0o700)
    obj=dict(format="audio-kg-r82-extension-engineering-proposal/1",head=head,batch="E02",seed=SEED,original_partition_sha256=p.PART,intake_sha256=e.PIN,union_sha256=p.UNION,prior_extension_sha256=E01,prior_r5_sha256=R5,scope="PROPOSED_ENGINEERING_ONLY",original100_unchanged=True,work_group="UNVERIFIED",runtime="NOT_ADMITTED",new_audio_calls=0,final_access=0,acceptedClaims=0,**a)
    h=i.write_private(dest/"membership.private.json",obj);i.need(e.load_pinned(dest/"membership.private.json",h)==obj,"readback")
    print("E02_PROPOSAL "+json.dumps(dict(proposal_sha256=h,head=head,batch="E02",planned=len(a["members"]),eligible_groups=a["eligible_groups"],geometry=a["geometry"],counts=a["counts"],original100_unchanged=True,prior_extension_excluded=20,work_group="UNVERIFIED",runtime="NOT_ADMITTED",new_audio_calls=0,final_access=0,acceptedClaims=0),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_extension_exclusion(self):
        z,g,part=p.Tests().fixture()
        # 125 members, after first20 only5 candidates remain; fail closed.
        a=p.choose(z,g,part);prior=dict(batch="E01",original_partition_sha256=p.PART,scope="PROPOSED_ENGINEERING_ONLY",final_access=0,acceptedClaims=0,members=a["members"])
        with self.assertRaises(ValueError):choose(z,g,part,prior)
        # Add 20 unique candidates, preserve E01 selection by keeping its existing order first.
        # Exercise generic selector independently of the exact prior receipt.
        import copy
        for n in range(125,145):
            h=i.digest(str(n).encode());gid=i.digest(("group"+str(n)).encode())
            z["rows"].append(dict(source_sha256=h,path="track"+str(n)+".mp3",metadata=dict(tags=dict(title="song"+str(n))),disposition="CANDIDATE_NOT_SELECTED"))
            g["groups"].append(dict(group_id=gid,state="UNVERIFIED_WORK_GROUP",members=[dict(source_sha256=h,group_id=gid,geometry="HISTORICAL_SUPPORTED_METADATA",exact_exposure=False,historical_hint_collision=False)]))
        z["counts"]["distinct_new_content_candidates"]=145
        old=[x["source_sha256"] for x in a["members"]];b=p.choose(z,g,part,prior_members=old,seed=SEED)
        self.assertEqual(len(b["members"]),20);self.assertFalse(set(old)&{x["source_sha256"] for x in b["members"]});self.assertEqual(b,p.choose(z,g,part,prior_members=old,seed=SEED))
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3])
