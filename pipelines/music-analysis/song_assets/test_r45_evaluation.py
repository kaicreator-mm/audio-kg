"""Generated metadata tests, never human listening evidence."""
import copy, hashlib, json, resource, time
from r45_evaluation import *
seed=b"synthetic-private-fixture-seed-32!!"
def fixture(n=5):
    return dict(format="r45-listening-lock/1",batch="generated-only",seed_commitment=hashlib.sha256(seed).hexdigest(),
        songs=[dict(id=f"s{i}",family=f"f{i}",original_sha=digest(["A",i]),rights_ref="fixture-only",
                    has_lyrics=True,language="test",style="test",baseline=dict(state="PLANNED",ref="fixture-B"),
                    references=[],slots={v:dict(state="PLANNED",dimension="naturalness",min_delta_milli=1000,
                        roster=[f"l{j}" for j in range(n)],plan_ref=f"plan-{i}-{v}",reference_mode="none") for v in VARIANTS}) for i in range(5)])
def vote(i,choice="candidate",familiar=True,a=2,b=4):
    return dict(listener=f"l{i}",choice=choice,local_a=a,local_v=b,whole_a=a,whole_v=b,
                language_familiar=familiar,style_familiar=familiar,evidence_ref="generated-vote")
def rec(song="s0",v="N",votes=None):
    return dict(song=song,variant=v,guard=dict(checks={k:"PASS" for k in GUARDS},local_lu_milli=200,
                whole_lu_milli=-200,evidence_ref="generated-guard"),votes=[vote(i) for i in range(3)] if votes is None else votes)
def assess(m,rs,**kwargs):
    return evaluate(m,digest(m),rs,verify_lock=kwargs.get("lock",lambda *_:True),
                    verify_vote=kwargs.get("vote",lambda *_:True),verify_guard=kwargs.get("guard",lambda *_:True))
def status(q):return q["results"][0]["status"]
def run():
    start=time.monotonic();cases=[]
    def check(name,fn):
        assert fn(),name;cases.append(name)
    def rejects(fn):
        try:fn()
        except (ValueError,TypeError):return True
        return False
    m=fixture()
    check("fixed_five_fifteen_missing",lambda: len(assess(m,[])["results"])==15 and assess(m,[])["improved"]==0)
    check("no_actual_preregistration_hold",lambda: assess(m,[rec()],lock=None)["status"]=="HOLD")
    check("strict_majority_fixed_denominator",lambda: status(assess(m,[rec()]))=="IMPROVED")
    check("missing_votes_retained",lambda: status(assess(fixture(6),[rec()]))=="NOT_IMPROVED")
    check("minimum_valid_three",lambda: status(assess(fixture(3),[rec(votes=[vote(0),vote(1)])]))=="NOT_ASSESSED")
    check("no_familiar_listener",lambda: status(assess(m,[rec(votes=[vote(i,familiar=False) for i in range(3)])]))=="NOT_ASSESSED")
    check("no_preference_valid_not_improvement",lambda: status(assess(fixture(3),[rec(votes=[vote(0),vote(1,"no_preference"),vote(2,"no_preference")])]))=="NOT_IMPROVED")
    check("unable_invalid_fixed_denominator",lambda: assess(m,[rec(votes=[vote(0),vote(1),vote(2,"unable")])])["results"][0]["valid"]==2)
    check("unverified_human_votes",lambda: status(assess(m,[rec()],vote=None))=="NOT_ASSESSED")
    check("unverified_technical_guard",lambda: status(assess(m,[rec()],guard=None))=="NOT_ASSESSED")
    z=rec();z["guard"]["local_lu_milli"]=201
    check("loudness_201_millilu_reject",lambda: status(assess(m,[z]))=="REJECTED")
    z=rec();z["guard"]["whole_lu_milli"]=None
    check("missing_loudness_not_assessed",lambda: status(assess(m,[z]))=="NOT_ASSESSED")
    z=rec();z["guard"]["checks"]["local_whole_no_degradation"]="FAIL"
    check("whole_degradation_reject",lambda: status(assess(m,[z]))=="REJECTED")
    z=rec();z["guard"]["checks"]["independent_truepeak"]="NOT_ASSESSED"
    check("truepeak_unknown",lambda: status(assess(m,[z]))=="NOT_ASSESSED")
    z=copy.deepcopy(m);z["songs"][0]["slots"]["N"]["min_delta_milli"]=3000
    check("locked_minimum_delta",lambda: status(assess(z,[rec()]))=="NOT_IMPROVED")
    z=rec();z["votes"][0]["local_v"]=1;z["votes"][1]["local_v"]=1;z["votes"][2]["local_v"]=1
    check("local_primary_degradation",lambda: status(assess(m,[z]))=="NOT_IMPROVED")
    check("duplicate_voter_rejected",lambda: rejects(lambda:assess(m,[rec(votes=[vote(0),vote(0),vote(1)])])))
    check("unknown_voter_rejected",lambda: rejects(lambda:assess(m,[rec(votes=[vote(0),vote(1),vote(99)])])))
    check("duplicate_comparison_rejected",lambda: rejects(lambda:assess(m,[rec(),rec()])))
    check("diagnostic_not_success_slot",lambda: rejects(lambda:assess(m,[rec(v="B")])))
    check("one_song_multiple_winners_once",lambda: assess(m,[rec(v="N"),rec(v="E"),rec(v="H")])["improved"]==1)
    check("three_song_target",lambda: assess(m,[rec(song=f"s{i}") for i in range(3)])["status"]=="EXPLORATORY_TARGET_MET")
    z=copy.deepcopy(m);z["songs"][1]["family"]=z["songs"][0]["family"]
    check("duplicate_family_rejected",lambda: rejects(lambda:validate_manifest(z)))
    z=copy.deepcopy(m);z["songs"][0]["references"]=[dict(role="guide",sha=digest("guide"),family="shared",grant_ref="g"),dict(role="scoring",sha=digest("scoring"),family="shared",grant_ref="g2")]
    check("reference_family_leak_rejected",lambda: rejects(lambda:validate_manifest(z)))
    z=copy.deepcopy(m);z["songs"][0]["slots"]["N"]["reference_mode"]="guide"
    check("missing_selected_reference_rejected",lambda: rejects(lambda:validate_manifest(z)))
    z=copy.deepcopy(m);z["songs"][0]["slots"]["N"]=dict(state="ABSTAIN",reason="fixture unavailable")
    check("abstain_slot_preserved",lambda: len(assess(z,[])["results"])==15 and status(assess(z,[]))=="ABSTAIN")
    check("abstain_cannot_replace",lambda: rejects(lambda:assess(z,[rec()])))
    check("manifest_drift_rejected",lambda: rejects(lambda:evaluate(m,digest(z),[],verify_lock=None,verify_vote=None,verify_guard=None)))
    lock=validate_manifest(m);pair=blind_pair(seed,m["seed_commitment"],lock,"s0","N","local")
    check("private_blind_pair_reproducible",lambda: pair==blind_pair(seed,m["seed_commitment"],lock,"s0","N","local") and len({x[0] for x in pair})==2)
    check("local_whole_codes_distinct",lambda: set(x[0] for x in pair).isdisjoint(x[0] for x in blind_pair(seed,m["seed_commitment"],lock,"s0","N","whole")))
    check("wrong_blind_seed_rejected",lambda: rejects(lambda:blind_pair(b"x"*32,m["seed_commitment"],lock,"s0","N","local")))
    check("missing_all_is_hold_not_quality",lambda: assess(m,[])["status"]=="HOLD" and assess(m,[])["quality"]=="NOT_ASSESSED" and not assess(m,[])["evidence_complete"])
    check("three_pass_with_missing_explicit_incomplete",lambda: assess(m,[rec(song=f"s{i}") for i in range(3)])["status"]=="EXPLORATORY_TARGET_MET" and not assess(m,[rec(song=f"s{i}") for i in range(3)])["evidence_complete"])
    z=copy.deepcopy(m)
    for song in z["songs"]:
        for v in VARIANTS:song["slots"][v]=dict(state="ABSTAIN",reason="generated only")
    check("all_abstained_fixed_denominator",lambda: assess(z,[])["status"]=="EXPLORATORY_TARGET_NOT_MET" and assess(z,[])["quality"]=="NOT_ASSESSED" and assess(z,[])["terminal_slots"]==15)
    def mutate_lock(mm,_):
        mm["songs"][0]["slots"]["N"]["roster"].clear();return True
    check("verification_callback_cannot_mutate_locked_input",lambda: status(assess(m,[rec()],lock=mutate_lock))=="IMPROVED" and validate_manifest(m)==lock)
    print(json.dumps(dict(result="PASS",case_count=len(cases),cases=cases,scope="generated metadata only",actual_listeners=0,actual_songs=0,preregistration="NOT_RUN",quality="NOT_ASSESSED",wall_seconds=time.monotonic()-start,rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024),sort_keys=True))
if __name__=="__main__":run()
