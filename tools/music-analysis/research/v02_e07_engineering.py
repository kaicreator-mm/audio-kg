"""E07 exact separately authorized extension membership; use shared engineering runner."""
import pathlib,sys,json,unittest
import sap
import v02_b4_engineering as common
import v02_extension_proposal as proposal
import v02_e07_proposal as selector
import r6_pitch_pair as pitch
import v02_e03_whole as whole
import r8_production_pair as prod
import r9_tonal_pair as tonal
import r10_timbre_pair as timbre
from music_algorithms import channel
import v02_exposure_control as e
import v02_local_intake as i
import v02_r1_retained as retained
import v02_batch3_tools as tools
import p09_native_batch_control as native
P=pathlib.Path
PIN="c46b467175d4931e22ac4021231b9e54ae1fd6d6181df78292a89804135d0fea"
PART=proposal.PART
STARTS=(1,5,9,13,17)
OWNER=7493178647
def membership(w):
    args=selector.inputs(w)
    q=e.load_pinned(w/"v02-e07-proposal-244-ce8f8327/membership.private.json",PIN)
    i.need(q["batch"]=="E07" and q["scope"]=="PROPOSED_ENGINEERING_ONLY" and q["original_partition_sha256"]==PART and q["refresh_sha256"]==selector.REFRESH and q["prior_feedback_sha256"]==selector.FEEDBACK and q["prior_readback_sha256"]==selector.READBACK and q["final_access"]==q["acceptedClaims"]==0,"exact proposal")
    a=selector.choose(*args);i.need(a["members"]==q["members"],"reproduced membership")
    return [r["source_sha256"] for r in q["members"]]
def admission(raw,head,pin):
    i.need(i.digest(raw)==pin,"admission pin")
    a=json.loads(raw)
    i.need(a==dict(decision="ADMIT_E07_ENGINEERING_FEEDBACK",head=head,owner_comment=OWNER,partition_sha256=PART,membership_sha256=PIN,batch="E07",ordinals=list(range(1,21)),scope="ENGINEERING_FEEDBACK_ONLY",native_calls=40,native_wall_cap=4400,native_output_cap=20*207*1024**2,clock_calls=20,clock_timeout_cap=3000,candidate_calls=30,candidate_wall_cap=3600,candidate_output_cap=30*262144,gpu_calls=0,provider_calls=0,asr_calls=0,acceptedClaims=0),"exact E07 admission")
    return a
def worker(w,d,bpin,n,k,start,apin,head):
    admission((d.parent/"controller-admission.json").read_bytes(),head,apin)
    selected=membership(w);i.need(start in STARTS and start<=n<start+4 and k in (0,1,2) and (k==0 or n==start) and d.name=="wave-"+str(start),"E07 exact tasks")
    b=e.load_pinned(d/"batch-result.json",bpin)
    i.need(b["scope"]=="R82_E07_ENGINEERING_BASELINE_ACTUAL" and all(r["source_sha256"] in selected[start-1:start+3] for r in b["rows"]),"E07 actual native scope")
    inventory=selector.inputs(w)[-1]["intake_view"]
    r,old,x,mp=retained.load_member(w,k,d,b,selected[n-1],inventory=inventory)
    v=tools.observe_retained(n,k,r,old,x,mp,conditional_audit=True)
    mono,_=channel.mean_mono(x);lo,hi=v["interval"];rate=r["clock"]["sample_rate_hz"]
    q=pitch.observe(mono)
    q["frames"]=[[sap.mapped(mp["target_start_frame"]+a,22050,rate),f,g] for a,f,g in q["frames"]]
    i.need(all(lo<=a<hi for a,_,_ in q["frames"]) and all(a[0]<b[0] for a,b in zip(q["frames"],q["frames"][1:])),"native pitch frame geometry")
    v["pitch"]=q
    if k==0:
        loaded=retained.load_member(w,0,d,b,selected[n-1],whole=True,inventory=inventory)
        routes={}
        def observe_features(a,z,M):
            routes.update(raw_cqt=tonal.observe(a,M),raw_stft=tonal.observe(z,M))
        v["whole"]=whole.observe(w,d,b,selected[n-1],loaded=loaded,feature_observer=observe_features)
        v["tonal"]=dict(format="audio-kg-r9-tonal-pair/1",source_sha256=selected[n-1],clock=v["whole"]["clock"],interval=v["whole"]["interval"],prior_seal_sha256=v["whole"]["prior_seal_sha256"],resampling_receipt_sha256=v["whole"]["resampling_receipt_sha256"],routes=routes,truth="NOT_ASSESSED")
        rr,_,pcm,mp=loaded;N=rr["clock"]["frame_count"];M=len(pcm)
        pair=timbre.Pair()
        q=prod.observe(pcm,spectrum_observer=pair.add)
        z=pair.finish()
        z["rows"]=[[sap.mapped(a,22050,rate),N if b==M else sap.mapped(b,22050,rate),l,g] for a,b,l,g in z["rows"]]
        z.update(source_sha256=selected[n-1],clock=rr["clock"],interval=[0,N],prior_seal_sha256=rr["seal"]["seal_sha256"],resampling_receipt_sha256=mp["resampling_receipt_sha256"]);v["timbre"]=z
        q["rows"]=[[sap.mapped(a,22050,rate),N if b==M else sap.mapped(b,22050,rate),l,g] for a,b,l,g in q["rows"]]
        q.update(source_sha256=selected[n-1],clock=rr["clock"],interval=[0,N],prior_seal_sha256=rr["seal"]["seal_sha256"],resampling_receipt_sha256=mp["resampling_receipt_sha256"]);v["production"]=q
    return v
def run(w,ev,dest,head,raw,pin):
    a=admission(raw,head,pin);selected=membership(w)
    return common.run_members(w,ev,dest,head,raw,pin,a,selected,profile="R82_E07_ENGINEERING",membership_pin=PIN,worker_path=P(__file__))
class Tests(unittest.TestCase):
    def test_geometry(self):
        clock=dict(sample_rate_hz=48000,frame_count=48000*180,source_channels=2)
        a=dict(format="audio-kg-r82-e07-engineering-wave/1",clock=clock,ordinal=1,batch="E07",membership_sha256=PIN,partition_candidate_sha256=PART,scope="ENGINEERING_FEEDBACK_ONLY",acceptedClaims=0)
        native.batch_clock_gate(clock,geometry_profile="R82_E07_ENGINEERING",authority=a)
        for x in (dict(a,ordinal=81),dict(a,membership_sha256="bad"),dict(a,scope="FINAL"),dict(a,batch="B5")):
            with self.assertRaises(ValueError):native.batch_clock_gate(clock,geometry_profile="R82_E07_ENGINEERING",authority=x)
    def test_admission(self):
        a=dict(decision="ADMIT_E07_ENGINEERING_FEEDBACK",head="h",owner_comment=OWNER,partition_sha256=PART,membership_sha256=PIN,batch="E07",ordinals=list(range(1,21)),scope="ENGINEERING_FEEDBACK_ONLY",native_calls=40,native_wall_cap=4400,native_output_cap=20*207*1024**2,clock_calls=20,clock_timeout_cap=3000,candidate_calls=30,candidate_wall_cap=3600,candidate_output_cap=30*262144,gpu_calls=0,provider_calls=0,asr_calls=0,acceptedClaims=0)
        raw=i.canonical(a);self.assertEqual(admission(raw,"h",i.digest(raw)),a)
        a["ordinals"][-1]=81;raw=i.canonical(a)
        with self.assertRaises(ValueError):admission(raw,"h",i.digest(raw))
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    elif sys.argv[1]=="worker":print(json.dumps(worker(P(sys.argv[2]),P(sys.argv[3]),sys.argv[4],int(sys.argv[5]),int(sys.argv[6]),int(sys.argv[7]),sys.argv[8],sys.argv[9]),sort_keys=True,allow_nan=False))
    else:
        w,ev,dest=map(P,sys.argv[1:4]);run(w,ev,dest,sys.argv[4],(ev/"controller-admission.json").read_bytes(),sys.argv[5])
