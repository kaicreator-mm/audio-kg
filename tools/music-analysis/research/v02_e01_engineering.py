"""E01 exact separately authorized extension membership; use shared engineering runner."""
import pathlib,sys,json,unittest
import sap
import v02_b4_engineering as common
import v02_extension_proposal as proposal
import v02_exposure_control as e
import v02_local_intake as i
import v02_r1_retained as retained
import v02_batch3_tools as tools
import p09_native_batch_control as native
P=pathlib.Path
PIN="833de103460e602d7751641bb46b67d9be50609a4d3315a018939644e89dcefc"
PART=proposal.PART
STARTS=(1,5,9,13,17)
OWNER=7493178647
def membership(w):
    z=e.load_pinned(w/"v02-b0-intake-244-b09fc6d2/intake.private.json",e.PIN)
    g=e.load_pinned(w/"v02-b0-exposure-union-244-5640329e/exposure-union.private.json",proposal.UNION)
    p=e.load_pinned(w/"v02-b0-clock-244-951b6e2f/partition-candidate.private.json",PART)
    q=e.load_pinned(w/"v02-e01-proposal-244-cced6f88/membership.private.json",PIN)
    i.need(q["batch"]=="E01" and q["scope"]=="PROPOSED_ENGINEERING_ONLY" and q["original_partition_sha256"]==PART and q["prior_r4_sha256"]==proposal.R4 and q["final_access"]==q["acceptedClaims"]==0,"exact proposal")
    a=proposal.choose(z,g,p);i.need(a["members"]==q["members"],"reproduced membership")
    return [r["source_sha256"] for r in q["members"]]
def admission(raw,head,pin):
    i.need(i.digest(raw)==pin,"admission pin")
    a=json.loads(raw)
    i.need(a==dict(decision="ADMIT_E01_ENGINEERING_FEEDBACK",head=head,owner_comment=OWNER,partition_sha256=PART,membership_sha256=PIN,batch="E01",ordinals=list(range(1,21)),scope="ENGINEERING_FEEDBACK_ONLY",native_calls=40,native_wall_cap=4400,native_output_cap=20*207*1024**2,clock_calls=20,clock_timeout_cap=3000,candidate_calls=30,candidate_wall_cap=2400,candidate_output_cap=30*262144,gpu_calls=0,provider_calls=0,asr_calls=0,acceptedClaims=0),"exact E01 admission")
    return a
def worker(w,d,bpin,n,k,start,apin,head):
    admission((d.parent/"controller-admission.json").read_bytes(),head,apin)
    selected=membership(w);i.need(start in STARTS and start<=n<start+4 and k in (0,1,2) and (k==0 or n==start) and d.name=="wave-"+str(start),"E01 exact tasks")
    b=e.load_pinned(d/"batch-result.json",bpin)
    i.need(b["scope"]=="R82_E01_ENGINEERING_BASELINE_ACTUAL" and all(r["source_sha256"] in selected[start-1:start+3] for r in b["rows"]),"E01 actual native scope")
    return tools.observe_retained(n,k,*retained.load_member(w,k,d,b,selected[n-1]),conditional_audit=True)
def run(w,ev,dest,head,raw,pin):
    a=admission(raw,head,pin);selected=membership(w)
    return common.run_members(w,ev,dest,head,raw,pin,a,selected,profile="R82_E01_ENGINEERING",membership_pin=PIN,worker_path=P(__file__))
class Tests(unittest.TestCase):
    def test_geometry(self):
        clock=dict(sample_rate_hz=48000,frame_count=48000*180,source_channels=2)
        a=dict(format="audio-kg-r82-e01-engineering-wave/1",clock=clock,ordinal=1,batch="E01",membership_sha256=PIN,partition_candidate_sha256=PART,scope="ENGINEERING_FEEDBACK_ONLY",acceptedClaims=0)
        native.batch_clock_gate(clock,geometry_profile="R82_E01_ENGINEERING",authority=a)
        for x in (dict(a,ordinal=81),dict(a,membership_sha256="bad"),dict(a,scope="FINAL"),dict(a,batch="B5")):
            with self.assertRaises(ValueError):native.batch_clock_gate(clock,geometry_profile="R82_E01_ENGINEERING",authority=x)
    def test_admission(self):
        a=dict(decision="ADMIT_E01_ENGINEERING_FEEDBACK",head="h",owner_comment=OWNER,partition_sha256=PART,membership_sha256=PIN,batch="E01",ordinals=list(range(1,21)),scope="ENGINEERING_FEEDBACK_ONLY",native_calls=40,native_wall_cap=4400,native_output_cap=20*207*1024**2,clock_calls=20,clock_timeout_cap=3000,candidate_calls=30,candidate_wall_cap=2400,candidate_output_cap=30*262144,gpu_calls=0,provider_calls=0,asr_calls=0,acceptedClaims=0)
        raw=i.canonical(a);self.assertEqual(admission(raw,"h",i.digest(raw)),a)
        a["ordinals"][-1]=81;raw=i.canonical(a)
        with self.assertRaises(ValueError):admission(raw,"h",i.digest(raw))
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    elif sys.argv[1]=="worker":print(json.dumps(worker(P(sys.argv[2]),P(sys.argv[3]),sys.argv[4],int(sys.argv[5]),int(sys.argv[6]),int(sys.argv[7]),sys.argv[8],sys.argv[9]),sort_keys=True,allow_nan=False))
    else:
        w,ev,dest=map(P,sys.argv[1:4]);run(w,ev,dest,sys.argv[4],(ev/"controller-admission.json").read_bytes(),sys.argv[5])
