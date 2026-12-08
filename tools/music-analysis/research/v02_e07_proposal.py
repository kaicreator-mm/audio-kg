"""E07 selection on immutable original plus append-only inventory."""
import pathlib,sys,json,unittest
import v02_e06_proposal as prev
import v02_extension_proposal as p
import v02_local_intake as i
import v02_exposure_control as e
P=pathlib.Path
E06="3127ed3c7252ac4217e8af21a8dd6009bad44447590b6117e25ee28bb628beea"
REFRESH="06eda2bc4c832fe559ce0979c55cebca656728be109dc248fa19399e65a63c23"
FEEDBACK="099830fc72ba73316270c0c1de5600e3957890b28c18c89dbd5c8195545df5fb"
READBACK="62d8c1f78254e3d62b8e71f8e5d276e87ea471c95ef5653f1e3656eb8ff142dd"
SOURCE="5fd22977c1e5ab7f56f7dcf8e14c3cf77517aff88ff45c10fa4da4fee35d1bce"
SEED="r82-extension-E07-v1"
def choose(z,g,part,prior,refresh):
    i.need(len(prior)==6 and [r["batch"] for r in prior]==["E%02d"%n for n in range(1,7)],"prior cohorts")
    i.need(prev.choose(z,g,part,*prior[:-1])["members"]==prior[-1]["members"],"reproduce original E06")
    m,u=refresh["intake_view"],refresh["union_view"]
    i.need(m["rows"][:len(z["rows"])]==z["rows"] and u["groups"][:len(g["groups"])]==g["groups"] and u["historical_hints"]==g["historical_hints"],"immutable prefix")
    return p.choose(m,u,part,prior_members=[x["source_sha256"] for r in prior for x in r["members"]],seed=SEED)
def inputs(w):
    z,g,part,*prior=prev.inputs(w)
    prior.append(e.load_pinned(w/"v02-e06-proposal-244-fe410509/membership.private.json",E06))
    refresh=e.load_pinned(w/"v02-extension-refresh-244-26731681/refresh.private.json",REFRESH)
    i.need(refresh["original_intake_sha256"]==e.PIN and refresh["original_union_sha256"]==p.UNION and refresh["partition_sha256"]==p.PART and refresh["original100_unchanged"] and refresh["final_access"]==refresh["actual_audio_decodes"]==refresh["acceptedClaims"]==0,"refresh scope")
    return z,g,part,prior,refresh
def run(w,dest,head):
    i.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh output")
    root=w/"v02-e06-feedback-244-5047b31e"
    f=e.load_pinned(root/"result.private.json",FEEDBACK);r=e.load_pinned(root/"readback.private.json",READBACK)
    i.need(f["source_receipt"]==r["source_receipt"]==SOURCE and r["feedback_sha256"]==FEEDBACK and f["valid"]==r["valid"]==19 and f["failed"]==r["failed"]==[14] and r["timbre_findings"]==r["markdown"]==19 and f["final_access"]==r["final_access"]==f["acceptedClaims"]==r["acceptedClaims"]==0,"actual R10")
    v=choose(*inputs(w));dest.mkdir(mode=0o700)
    obj=dict(format="audio-kg-r82-extension-engineering-proposal/1",head=head,batch="E07",seed=SEED,original_partition_sha256=p.PART,intake_sha256=e.PIN,union_sha256=p.UNION,refresh_sha256=REFRESH,prior_feedback_sha256=FEEDBACK,prior_readback_sha256=READBACK,prior_extension_sha256=[prev.prev.prev.prev.prev.E01,prev.prev.prev.prev.E02,prev.prev.prev.E03,prev.prev.E04,prev.E05,E06],scope="PROPOSED_ENGINEERING_ONLY",original100_unchanged=True,work_group="UNVERIFIED",runtime="NOT_ADMITTED",new_audio_calls=0,final_access=0,acceptedClaims=0,**v)
    h=i.write_private(dest/"membership.private.json",obj);i.need(e.load_pinned(dest/"membership.private.json",h)==obj,"membership readback")
    print("E07_PROPOSAL "+json.dumps(dict(proposal_sha256=h,head=head,batch="E07",planned=len(v["members"]),eligible_groups=v["eligible_groups"],remaining_after_selection=v["eligible_groups"]-20,geometry=v["geometry"],counts=v["counts"],refresh_sha256=REFRESH,original100_unchanged=True,prior_extension_excluded=120,work_group="UNVERIFIED",runtime="NOT_ADMITTED",new_audio_calls=0,final_access=0,acceptedClaims=0),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_append_only(self):
        import copy
        z,g,part=p.Tests().fixture()
        def extend(z,g,lo,hi):
            for n in range(lo,hi):
                h=i.digest(str(n).encode());gid=i.digest(("group"+str(n)).encode())
                z["rows"].append(dict(source_sha256=h,path="track"+str(n)+".mp3",metadata=dict(tags=dict(title="song"+str(n))),disposition="CANDIDATE_NOT_SELECTED"))
                g["groups"].append(dict(group_id=gid,state="UNVERIFIED_WORK_GROUP",members=[dict(source_sha256=h,group_id=gid,geometry="HISTORICAL_SUPPORTED_METADATA",exact_exposure=False,historical_hint_collision=False)]))
            z["counts"]["distinct_new_content_candidates"]=len(z["rows"])
        extend(z,g,125,236)
        prior=[]
        for n in range(1,7):
            a=p.choose(z,g,part,prior_members=[x["source_sha256"] for r in prior for x in r["members"]],seed="r82-extension-E%02d-v1"%n)
            a.update(batch="E%02d"%n,original_partition_sha256=p.PART,scope="PROPOSED_ENGINEERING_ONLY",final_access=0,acceptedClaims=0,prior_extension_sha256=[prev.prev.prev.prev.prev.E01,prev.prev.prev.prev.E02,prev.prev.prev.E03,prev.prev.E04,prev.E05,E06][:n-1])
            if n==2:a["prior_extension_sha256"]=prev.prev.prev.prev.prev.E01
            prior.append(a)
        m,u=copy.deepcopy(z),copy.deepcopy(g);extend(m,u,236,276)
        ref=dict(intake_view=m,union_view=u)
        a=choose(z,g,part,prior,ref);self.assertEqual(len(a["members"]),20);self.assertEqual(a,choose(z,g,part,prior,ref));self.assertEqual(len({x["source_sha256"] for r in prior+[a] for x in r["members"]}),140)
        m["rows"][0]["path"]="changed"
        with self.assertRaises(ValueError):choose(z,g,part,prior,ref)
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3])
