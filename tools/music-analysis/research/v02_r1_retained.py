"""R8.2 R1 retained matched strategy and representative interval diagnostic.
No original decode, no resample recomputation, no publication or promotion.
"""
import pathlib,json,sys,os,fcntl,shutil,time,sqlite3,base64
import numpy as np
import sap
import sap_v2_contract as c
import pipeline_v2_pcm as pcm
import v02_exposure_control as e
import v02_local_intake as i
import v02_canary_plan as canary
import r04_matched_strategy as m
from music_algorithms import channel,features,periodicity,harmony
from song_assets.pipeline_v2_local_process import Limits,run_json
P=pathlib.Path;ROOT=P(__file__).resolve().parents[3]
RUN="v02-b1-dev-5-12-244-4a9d3bf0"
PINS={5:"04b0b6b0a26bb00ef57cb49252301ee7de841198675adb20dcc65f35e3448aa6",9:"a09fa1654bc470acdd07c3481b790f870c4ec88c9fb2513c8b38e8eab5fdc5b8"}
# Three admission-only, three algorithmic fallback, two predeclared additional sections.
TASKS=[(5,0),(6,0),(8,0),(7,0),(10,0),(12,0),(6,1),(6,2)]
def task(n,k):
    c.need((n,k) in TASKS,"R1 bounded task")
    return 5 if n<9 else 9
def bound(clock,k):
    R,N=clock["sample_rate_hz"],clock["frame_count"];L=20*R
    c.need(k in (0,1,2) and N>=L,"R1 interval")
    start=[0,(N-L)//2,N-L][k]
    return [start,start+L]
def load(w,n,k):
    start=task(n,k);d=w/RUN/("wave-"+str(start))
    return load_wave(w,n,k,d,PINS[start],start)
def load_wave(w,n,k,d,expected_pin,start,*,whole=False):
    c.need(type(whole) is bool and (not whole or k==0),"retained whole scope")
    batch=e.load_pinned(d/"batch-result.json",expected_pin)
    part=e.load_pinned(w/"v02-b0-clock-244-951b6e2f/partition-candidate.private.json",canary.PART)
    c.need(type(n) is int and 1<=n<=60,"R1 bounded development ordinal")
    h=part["dev"][n-1]
    c.need(h not in part["iteration_candidate"]+part["locked_final_candidate"],"R1 exact dev source")
    return load_member(w,k,d,batch,h,whole=whole)

def load_member(w,k,d,batch,h,*,whole=False,inventory=None):
    """Shared retained member mechanics; caller binds exact admitted membership."""
    c.need(type(whole) is bool and (not whole or k==0),"retained whole scope")
    matches=[x for x in batch["rows"] if x["source_sha256"]==h]
    c.need(len(matches)==1,"exact retained wave member")
    r=matches[0]
    z=e.load_pinned(w/"v02-b0-intake-244-b09fc6d2/intake.private.json",e.PIN) if inventory is None else inventory;row=next(x for x in e.source_rows(z) if x["source_sha256"]==h)
    source_path=P(z["root"])/row["path"];c.need(P(z["root"])==P("/mnt/e/Music/MM") and source_path.resolve().is_relative_to(P(z["root"]).resolve()) and not source_path.is_symlink() and list(i.stamp(source_path))==row["stamp"],"R1 source drift")
    seal=r["seal"];pkg=d/("delivery-"+h)/"published"/h/seal["build_id"]
    c.need(sap.verify(pkg,expected_seal=seal["seal_sha256"])==seal["build_id"],"R1 prior seal")
    plan=sap.read_json(pkg/"evidence/p08-plan.json");archive=sap.read_json(pkg/"evidence/p08-originals.json")["objects"]
    db=sqlite3.connect("file:"+str(d/"unified.sqlite")+"?mode=ro",uri=True)
    payloads=[]
    try:
        for seq,oid in ((1,"source-clock"),(2,"native-chords")):
            x=next(o for o in plan["observations"] if o["id"]==oid);pin=x["receipt_sha256"];raw=base64.b64decode(archive[pin],validate=True)
            c.need(i.digest(raw)==pin,"R1 archived receipt pin");rec=json.loads(raw)
            term=db.execute("select state,terminal from sap_v2_trial_reservation where arm=? and sequence=?",(r["arm_sha256"],seq)).fetchone()
            c.need(term is not None and term[0]=="DONE" and i.digest(term[1])==r["terminal_sha256"][seq-1] and json.loads(term[1])==rec["terminal"],"R1 actual terminal")
            payloads.append(rec["payload"])
    finally:db.close()
    prep,mix=payloads;raw=c.canonical(prep["prepared"]);rr=c.canonical(mix["resampled"]);source=prep["prepared"]["source"];obs=mix["observation"]
    c.need(source["content_sha256"]==h and obs["clock"]==r["clock"] and obs["interval"]==r["interval"]==bound(r["clock"],0) and obs["prepared_sha256"]==i.digest(raw) and obs["resampled_sha256"]==i.digest(rr),"R1 exact prior payload")
    lo,hi=(0,r["clock"]["frame_count"]) if whole else bound(r["clock"],k)
    x,mp=pcm.region(d/h,rr,i.digest(rr),raw,i.digest(raw),source,source_path,lo,hi,authorize=lambda s:s==source)
    return r,obs,x,mp
def observed(w,n,k):
    r,old,x,mp=load(w,n,k)
    mono,projection=channel.mean_mono(x);c.need(projection["retained_energy_ratio"] is None or projection["retained_energy_ratio"]>=.1,"R1 cancellation")
    chroma,beats,hop=features.observe(mono,22050);peaks=periodicity.candidates(x,22050)
    pin=i.digest(np.ascontiguousarray(chroma).tobytes());lo,hi=bound(r["clock"],k);R=r["clock"]["sample_rate_hz"]
    def back(v):return lo if v==0 else hi if v==len(x) else min(hi,max(lo,sap.mapped(mp["target_start_frame"]+v,22050,R)))
    result=m.compare(chroma,beats,peaks,len(x),hop)
    if k==0:
        # Match original baseline exactly, not just coverage. One extra cheap
        # fixed-label calculation; no duplicate shared feature extraction.
        bounds=list(range(0,len(x),2*22050))+[len(x)]
        fixed=[dict(start_frame=back(a),end_frame=back(b),label=None if v is None else list(v),state="ABSTAIN" if v is None else "CANDIDATE") for a,b,v in harmony.predict_chords(chroma,list(zip(bounds,bounds[1:])),hop)]
        c.need(old["feature"]["sha256"]==pin and old["chords"]==fixed and old["beats"]==sorted(set(back(v) for v in beats if back(v)<hi)) and old["periodicity"]==peaks,"R1 baseline exact equivalence")
    return dict(ordinal=n,section=k,source_sha256=r["source_sha256"],clock=r["clock"],interval=[lo,hi],original_mix_terminal_sha256=r["terminal_sha256"][1],original_seal_sha256=r["seal"]["seal_sha256"],feature_sha256=pin,baseline_exact=(k==0),comparison=result,feature_calls=1,additional_fixed_label_calls=int(k==0),native_decodes=0,resample_calls=0,independent_truth="NOT_ASSESSED",acceptedClaims=0)
def run(w,head,dest,admission,pin):
    a=json.loads(admission);c.need(i.digest(admission)==pin and a["head"]==head and a["tasks"]==[list(t) for t in TASKS] and a["decision"]=="ADMIT_R1_RETAINED_MATCHED" and a["calls"]==8 and a["wall_cap"]==640 and a["host_cap"]==4*1024**3 and a["output_cap"]==8*262144,"R1 scope")
    c.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"R1 fresh result")
    lock=P(sap.read_json(w/"config-7f8ca05.json")["locks"]["akg_manual"]);c.need(lock.is_file() and not lock.is_symlink(),"R1 lock")
    with lock.open("rb") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        mem=int(next(x.split()[1] for x in P("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")))*1024
        c.need(mem>=6*1024**3 and shutil.disk_usage(w).free>=1024**3,"R1 resource")
        dest.mkdir(mode=0o700)
        ap=i.write_private(dest/"admission.private.json",dict(controller=a,ram=mem,reference="predeclared first/middle/last20s; no independent truth",scope="paired candidate mechanics, native mapping, time-weighted coverage and cost; exact prior first20 baseline; no route promotion"))
        results=[]
        for n,k in TASKS:
            print("R1_RUN",n,k,flush=True)
            o=run_json([sys.executable,str(P(__file__).resolve()),"worker",str(w),str(n),str(k)],cwd=ROOT,env=dict(os.environ,CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMBA_NUM_THREADS="1",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1"),limits=Limits(80,4*1024**3,262144,262144))
            i.write_private(dest/("attempt-%02d-%d.json"%(n,k)),o)
            c.need(o["status"]=="DONE","R1 actual bounded worker failure")
            z=o["payload"];c.need(z["ordinal"]==n and z["section"]==k and z["native_decodes"]==z["resample_calls"]==0 and z["baseline_exact"]==(k==0),"R1 actual output")
            results.append(dict(result=z,observed={q:o[q] for q in ("wall_seconds","wall_seconds_ceiling","wait4_peak_rss_bytes","stdout_bytes_observed","stderr_bytes_observed")}))
            print("R1_DONE",n,k,z["comparison"]["route"],z["comparison"]["fixed"]["coverage"],z["comparison"]["adaptive"]["coverage"],flush=True)
        obj=dict(format="audio-kg-r82-r1-retained-matched/1",head=head,admission_sha256=ap,rows=results,actual_calls=len(results),native_decodes=0,resample_calls=0,heldout_decodes=0,acceptedClaims=0)
        rp=i.write_private(dest/"result.private.json",obj);print("R82_R1",json.dumps(dict(result_sha256=rp,**obj),sort_keys=True),flush=True)
if __name__=="__main__":
    if sys.argv[1]=="worker":print(json.dumps(observed(P(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4])),allow_nan=False,separators=(",",":")),flush=True)
    else:
        w,ev,dest=map(P,sys.argv[1:4]);run(w,sys.argv[4],dest,(ev/"controller-admission.json").read_bytes(),sys.argv[5])
