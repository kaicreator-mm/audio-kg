"""E05 deterministic next cohort; previous actual assets verified, no audio."""
import pathlib,sys,json,unittest
import v02_extension_proposal as p
import v02_e04_proposal as prev
import v02_exposure_control as e
import v02_local_intake as i
P=pathlib.Path
E04="4cea625b7c0660f91b5a1254ed02ff1fa3a1358a3f6d565e3effe9871b19ddec"
FEEDBACK="313bf772c64a532b1daf854b5f641f807a43787be9b128f74b25bc1d4cc540c4"
READBACK="66f9aa680b41230e4f237f99ff3785591d2ea82aa624dde0e5208962900daae7"
SOURCE="4408c49635c0c52dc04bab79f00f09399cebabd3429e3dcd2ddf3857612bccc8"
SEED="r82-extension-E05-v1"
def inputs(w):
    z,g,part,a,b,c=prev.inputs(w)
    d=e.load_pinned(w/"v02-e04-proposal-244-02c958b5/membership.private.json",E04)
    return z,g,part,a,b,c,d
def choose(z,g,part,a,b,c,d):
    i.need(prev.choose(z,g,part,a,b,c)["members"]==d["members"] and d["batch"]=="E04" and d["prior_extension_sha256"]==[prev.prev.prev.E01,prev.prev.E02,prev.E03],"prior E04")
    return p.choose(z,g,part,prior_members=[x["source_sha256"] for r in (a,b,c,d) for x in r["members"]],seed=SEED)
def run(w,dest,head):
    i.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh output")
    root=w/"v02-e04-feedback-244-b48da54d"
    f=e.load_pinned(root/"result.private.json",FEEDBACK);r=e.load_pinned(root/"readback.private.json",READBACK)
    i.need(f["source_receipt"]==r["source_receipt"]==SOURCE and r["feedback_sha256"]==FEEDBACK and f["valid"]==r["valid"]==19 and f["failed"]==r["failed"]==[20] and r["production_findings"]==19 and r["markdown"]==19 and f["final_access"]==r["final_access"]==f["acceptedClaims"]==r["acceptedClaims"]==0,"actual R8")
    v=choose(*inputs(w));dest.mkdir(mode=0o700)
    obj=dict(format="audio-kg-r82-extension-engineering-proposal/1",head=head,batch="E05",seed=SEED,original_partition_sha256=p.PART,intake_sha256=e.PIN,union_sha256=p.UNION,prior_extension_sha256=[prev.prev.prev.E01,prev.prev.E02,prev.E03,E04],prior_feedback_sha256=FEEDBACK,prior_readback_sha256=READBACK,scope="PROPOSED_ENGINEERING_ONLY",original100_unchanged=True,work_group="UNVERIFIED",runtime="NOT_ADMITTED",new_audio_calls=0,final_access=0,acceptedClaims=0,**v)
    h=i.write_private(dest/"membership.private.json",obj);i.need(e.load_pinned(dest/"membership.private.json",h)==obj,"membership readback")
    print("E05_PROPOSAL "+json.dumps(dict(proposal_sha256=h,head=head,batch="E05",planned=len(v["members"]),eligible_groups=v["eligible_groups"],geometry=v["geometry"],counts=v["counts"],original100_unchanged=True,prior_extension_excluded=80,work_group="UNVERIFIED",runtime="NOT_ADMITTED",new_audio_calls=0,final_access=0,acceptedClaims=0),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_four_prior(self):
        z,g,part=p.Tests().fixture()
        for n in range(125,205):
            h=i.digest(str(n).encode());gid=i.digest(("group"+str(n)).encode())
            z["rows"].append(dict(source_sha256=h,path="track"+str(n)+".mp3",metadata=dict(tags=dict(title="song"+str(n))),disposition="CANDIDATE_NOT_SELECTED"))
            g["groups"].append(dict(group_id=gid,state="UNVERIFIED_WORK_GROUP",members=[dict(source_sha256=h,group_id=gid,geometry="HISTORICAL_SUPPORTED_METADATA",exact_exposure=False,historical_hint_collision=False)]))
        z["counts"]["distinct_new_content_candidates"]=205
        a=p.choose(z,g,part);a.update(batch="E01",original_partition_sha256=p.PART,scope="PROPOSED_ENGINEERING_ONLY",final_access=0,acceptedClaims=0)
        b=prev.prev.prev.choose(z,g,part,a);b.update(batch="E02",prior_extension_sha256=prev.prev.prev.E01)
        c=prev.prev.choose(z,g,part,a,b);c.update(batch="E03",prior_extension_sha256=[prev.prev.prev.E01,prev.prev.E02])
        d=prev.choose(z,g,part,a,b,c);d.update(batch="E04",prior_extension_sha256=[prev.prev.prev.E01,prev.prev.E02,prev.E03])
        q=choose(z,g,part,a,b,c,d);self.assertEqual(len({x["source_sha256"] for r in (a,b,c,d,q) for x in r["members"]}),100);self.assertEqual(q,choose(z,g,part,a,b,c,d))
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3])
