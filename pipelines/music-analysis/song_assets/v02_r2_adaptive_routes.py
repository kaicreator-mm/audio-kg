"""D04 source-adaptive diagnostic routing. No automatic adoption or dispatch."""
import math,json,hashlib
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly
from music_algorithms.mix_energy import observe
from v02_r2_knowledge_context import canonical,sha,require
from v02_r2_drive_exchange import inspect_return
ROUTE="R82-EVAL-MIX-ENERGY-1"
STRUCTURE={"R82-EVAL-WHOLE-RECURRENCE-1","R82-EVAL-R7-NOVELTY-1","R82-EVAL-RECURRENCE-SEQUENCES-1"}
MAX_FRAMES=360*48000
def plan(candidate,public,raw,terminal_raw,catalog,*,expected_candidate_sha256,expected_terminal_sha256,expected_response_sha256,budget_samples,pcm_available):
    require(sha(canonical(candidate))==expected_candidate_sha256 and sha(raw)==expected_response_sha256 and sha(terminal_raw)==expected_terminal_sha256,"receipt pins")
    term=json.loads(terminal_raw);require(term["response_sha256"]==expected_response_sha256,"terminal response")
    require(set(public)=={x["name"] for x in candidate["files"]} and all(len(public[x["name"]])==x["bytes"] and sha(public[x["name"]])==x["sha256"] for x in candidate["files"]),"input pins")
    a=candidate["anchor"];c=a["clock"];n,r,ch=c["frame_count"],c["sample_rate_hz"],c["source_channels"]
    require(type(budget_samples) is int and budget_samples>=0 and type(pcm_available) is bool,"budget or availability")
    e=json.loads(public["01_EVIDENCE.json"]);ac=json.loads(public["06_MEASURED_ACOUSTICS.json"])
    require(e["identity"]["source_sha256"]==ac["source_sha256"]==candidate["source_sha256"] and ac["clock"]==c,"source clock")
    targets=[];state="NO_CHANGE";reason="NO_QUALIFIED_REQUEST"
    if term["state"]=="SUCCESS":
        inv=json.loads(public["11_EVIDENCE_INVENTORY.json"]);report=inspect_return(candidate,inv,raw,expected_response_sha256=expected_response_sha256)
        require(report["disposition"]=="CANDIDATE_ONLY" and sha(canonical(report))==term["inspection_sha256"],"inspection pin")
        z=json.loads(raw)
        targets=sorted({x["target"] for g in z["feedback"].values() for x in g["items"] if x["target"] in catalog["capabilities"]})
        if set(targets)&STRUCTURE and e["summary"]["E_MISSING"]["roles"]["sections"]=="NOT_RUN":
            cap=catalog["capabilities"].get(ROUTE,{})
            if cap.get("qualification")!="LIMITED" or cap.get("dispatch_authorized") is not False or cap.get("entry")!="observe":
                reason="CAPABILITY_NOT_AVAILABLE"
            elif not pcm_available:reason="MISSING_PCM"
            elif r not in (44100,48000) or ch not in (1,2) or not 0<n<=360*r:reason="OUTSIDE_HISTORICAL_SCOPE"
            elif n*ch>budget_samples:reason="SAMPLE_BUDGET"
            else:state="LOCAL_CANDIDATE";reason="STRUCTURE_GAP_COMPLEMENTARY_ENERGY"
    else:require(term["state"]=="FAILED_OR_BLOCKED","unknown terminal")
    return {"format":"audio-kg-r2-adaptive-route/1","source_sha256":candidate["source_sha256"],"candidate_sha256":expected_candidate_sha256,
       "terminal_sha256":expected_terminal_sha256,"response_sha256":expected_response_sha256,"clock":c,"pcm_sha256":ac["pcm_sha256"],
       "baseline_sha256":sha(public["06_MEASURED_ACOUSTICS.json"]),"targets":targets,"state":state,"reason":reason,
       "route":ROUTE if state=="LOCAL_CANDIDATE" else None,"budget_samples":budget_samples,
       "reference_gated_targets":sorted(set(targets)-{"R82-EVAL-R8-RMS-1"}),"fallback":"RETAIN_ORIGINAL_EVIDENCE",
       "production_adoption":"NOT_AUTHORIZED","acceptedClaims":0,"dispatch_authorized":False}

def execute(p,baseline,pcm_path,*,expected_plan_sha256):
    require(sha(canonical(p))==expected_plan_sha256 and p["format"]=="audio-kg-r2-adaptive-route/1" and p["dispatch_authorized"] is False,"plan pin")
    require(sha(canonical(baseline))==p["baseline_sha256"] and baseline["source_sha256"]==p["source_sha256"] and baseline["pcm_sha256"]==p["pcm_sha256"] and baseline["clock"]==p["clock"],"baseline pin")
    out={"plan_sha256":expected_plan_sha256,"state":p["state"],"reason":p["reason"],"baseline_windows":len(baseline["one_second_windows"]),"fallback":p["fallback"],"acceptedClaims":0,"independent_accuracy":"NOT_ASSESSED"}
    if p["state"]=="NO_CHANGE":return out
    require(p["state"]=="LOCAL_CANDIDATE" and p["route"]==ROUTE,"route state")
    c=p["clock"];n,r,ch=c["frame_count"],c["sample_rate_hz"],c["source_channels"]
    require(r in (44100,48000) and ch in (1,2) and 0<n<=360*r and n*ch<=p["budget_samples"],"execution budget")
    path=Path(pcm_path)
    with path.open("rb") as f:require(hashlib.file_digest(f,"sha256").hexdigest()==p["pcm_sha256"],"PCM pin")
    require(path.stat().st_size==n*ch*4,"PCM geometry")
    x=np.memmap(path,dtype="<f4",mode="r",shape=(n,ch));require(np.isfinite(x).all(),"finite PCM")
    g=math.gcd(r,22050);mono=resample_poly(x.mean(axis=1),22050//g,r//g)
    # Retain historical four-second block size; partial final block stays explicit.
    spans=[(lo,min(lo+4*22050,len(mono))) for lo in range(0,len(mono),4*22050)]
    result=observe(mono,spans,22050)
    # Paired diagnostic baseline: aggregate retained 1s mean-square windows on
    # same native four-second geometry; not the same channel mix or bandwidth.
    blocks=[];windows=baseline["one_second_windows"];at=0
    for i in range(0,len(windows),4):
        group=windows[i:i+4];lo=group[0]["start_frame"];hi=group[-1]["end_frame"]
        require(lo==at and all(v["start_frame"]==lo+j*r and v["end_frame"]==min(lo+(j+1)*r,n) for j,v in enumerate(group)),"baseline windows")
        ms=sum((v["end_frame"]-v["start_frame"])*10**(v["rms_dbfs"]/10) for v in group)/(hi-lo)
        blocks.append({"start_frame":lo,"end_frame":hi,"db":10*math.log10(max(ms,1e-16)),"usable":hi-lo>=2*r});at=hi
    require(at==n and len(blocks)==len(result["blocks"]),"paired geometry")
    base=[b["start_frame"] for a,b in zip(blocks,blocks[1:]) if a["usable"] and b["usable"] and abs(b["db"]-a["db"])>=6]
    cand=[round(v["frame"]*r/22050) for v in result["boundaries"]]
    require(all(0<v<n for v in cand),"candidate source locator")
    return out|{"baseline_boundaries":base,"candidate_boundaries":cand,"matched_exact_frames":len(set(base)&set(cand)),
       "baseline_only":sorted(set(base)-set(cand)),"candidate_only":sorted(set(cand)-set(base)),
       "analysis_rate":22050,"block_seconds":4,"threshold_db":6,"comparison":"STEREO_RMS_VS_RESAMPLED_MONO_ENERGY_NOT_ACCURACY",
       "candidate":result,"production_adoption":"NOT_AUTHORIZED"}
