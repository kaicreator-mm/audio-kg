"""Actual same-source acoustic diagnostic and controlled exact-mixture tests."""
import argparse,pathlib,time,resource
from evaluate_v02_r31_new_source_pilot import run,exact,sha,canonical,need
from music_algorithms.vocal_mixture_consistency import *
def controls():
    t=np.arange(44100*2)/44100
    v=.2*(1+.4*np.sin(2*np.pi*2*t))*np.sin(2*np.pi*350*t);o=.25*np.sin(2*np.pi*1750*t)
    v=np.stack([v,.8*v],axis=1);o=np.stack([.7*o,o],axis=1);m=v+o
    # Separate errors at known frequencies: vocal only, other only, equal, cancellation.
    e=.04*np.stack([np.sin(2*np.pi*350*t),np.sin(2*np.pi*350*t)],axis=1)
    f=.04*np.stack([np.sin(2*np.pi*1750*t),np.sin(2*np.pi*1750*t)],axis=1)
    rows=[]
    for name,a,b in [("vocal_error",v+e,o),("other_error",v,o+f),("equal_error",v+e/2,o+e/2),("cancelling_error",v+e,o-e)]:
        q={}
        for route in ROUTES:
            x,y=project(m,a,b,route)
            q[route]={"vocal_error_rms":rms(x-v),"other_error_rms":rms(y-o),"joint_error_rms":float(np.sqrt((rms(x-v)**2+rms(y-o)**2)/2)),"reconstruction_relative_rms":ratio(m-x-y,m)}
        rows.append({"case":name,"routes":q})
    return rows
def evaluate(w,out,*,role_observer=None):
    d=w/"v02-r3-cpu-models-376-7546381358";prior={}
    for group,h in [(1,"d4f85e18fd36a3d86c0246651d9fa06fbfb5a8fca8cb7b4861ceee4d664c3e90"),(2,"0969dcccc252f280468b2acfce3a1e4e7417e23586c3dbdcf2be037b76f117b3")]:
        j=exact(d/f"r31-fixed20-81ef5b65-g{group:02}/result.json",h)
        prior.update({r["clip"]["id"]:r for r in j["separation_receipt"]["rows"] if r["clip"]["ordinal"] in (4,13)})
    begin=time.monotonic();controlled=controls();scratch_path=[]
    def observer(scratch,rr,sources,sep):
        scratch_path.append(scratch);items=[];t=time.process_time()
        for row in rr["rows"]:
            c=row["clip"];cid=c["id"];old=prior[cid];need(c["native_frames"]==old["clip"]["native_frames"] and c["input_sha256"]==old["clip"]["input_sha256"],"same original support")
            def load(role,h):
                b=(scratch/(cid+"-"+role+".f32")).read_bytes();need(sha(b)==h,"role bytes")
                if role_observer is not None:
                    from v02_r31_reference_observer import pinned_role
                    return pinned_role(b,h)
                return np.frombuffer(b,dtype="<f4").reshape(-1,2)
            s=row["separation"];need(all(s[k]==old["separation"][k] for k in ("vocals_sha256","residual_sha256")),"same original role bytes")
            m=load("mix",c["input_sha256"]);v=load("vocals",s["vocals_sha256"]);o=load("residual",s["residual_sha256"])
            q=compare(m,v,o);need(abs(q["baseline"]["relative_rms"]-s["sum_residual_rms"]/s["mix_rms"])<1e-6,"baseline consistency")
            item={"ordinal":c["ordinal"],"clip":c,"role_sha256":[s["vocals_sha256"],s["residual_sha256"]],"diagnostic":q}
            if role_observer is not None:item["envelope_reference"]=role_observer(c,s,v,o)
            items.append(item)
        return {"items":items,"source_rows":sources,"separation_wall_seconds":sep,"diagnostic_cpu_seconds":time.process_time()-t,"temporary_bytes":sum(p.stat().st_size for p in scratch.rglob("*") if p.is_file())}
    result=run(w,out,(4,13),acoustic_observer=observer)
    need(len(result["items"])==4 and len(scratch_path)==1 and not scratch_path[0].exists(),"scratch released")
    result.update(format="audio-kg-r31-mixture-consistency-result/1",controls=controlled,scope="DEV_ACOUSTIC_DIAGNOSTIC_ONLY",scratch_released=True,new_pcm_cache_bytes=0,total_wall_seconds=time.monotonic()-begin,peak_parent_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,production_adoption=False)
    if role_observer is not None:
        result.update(format="audio-kg-r31-acoustic-reference-result/1",scope="SAME_SOURCE_DESCRIPTIVE_DIAGNOSTIC_ONLY",acceptedClaims=0,provider_calls=0,gpu=False,independent_accuracy="NOT_ASSESSED")
    b=canonical(result)
    need(len(b)<=1048576,"bounded diagnostic result")
    with out.open("xb") as f:f.write(b)
    print("RESULT",sha(b),len(b),canonical(result).decode(),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args();evaluate(a.work,a.out)
