"""Bounded multiscale estimated-stem energy, not instrument or section truth."""
from collections import defaultdict
import math
from pathlib import Path
import numpy as np
import soundfile as sf
import sap

def boundary_candidates(by_frame,R):
    """Coincident arrangement-energy changes, not labeled sections."""
    ranked=[]
    for frame,changes in sorted(by_frame.items()):
        if len(changes)<2:continue
        score=sum(min(18.,abs(z["delta_db"])) for z in changes)
        ranked.append({"boundary_frame":frame,"start_frame":frame-2*R,"end_frame":frame+2*R,
                       "track_count":len(changes),"score":score,
                       "changes":[{"track":z["track"],"delta_db":z["delta_db"],"direction":z["direction"]} for z in sorted(changes,key=lambda z:z["track"])],
                       "state":"MULTITRACK_ENERGY_CHANGE_NOT_SECTION_TRUTH"})
    chosen=[]
    for z in sorted(ranked,key=lambda z:(-z["track_count"],-z["score"],-sum(abs(c["delta_db"]) for c in z["changes"]),z["boundary_frame"])):
        if all(abs(z["boundary_frame"]-v["boundary_frame"])>=4*R for v in chosen):
            chosen.append(z)
            if len(chosen)==8:break
    return sorted(chosen,key=lambda z:z["boundary_frame"])

def measure(root,artifacts,N,R):
    # Only qualified source/stem geometry; no inferred alignment from length.
    selected={a["id"]:a for a in artifacts if a["id"] in sap.TRACKS and a["waveform"] and a["waveform"]["mapping"]=="ALIGNED_FULL"}
    if set(selected)!=sap.TRACKS:return None
    recipe={"format":"sap-stem-activity-recipe/2","numpy":np.__version__,"soundfile":sf.__version__,
            "rms":"all channels squared mean of decoded float samples; source-frame half-open windows",
            "window_seconds":[1,4],"comparison":"2 full seconds before and after each one-second grid boundary; min 6dB contrast, one side >=10% track maximum RMS; floor max(1e-5,1% track maximum RMS)",
            "selection":"top two rises and two falls per track by absolute dB contrast, suppress same-track same-direction boundaries less than 4 seconds apart",
            "boundary_selection":"coincident qualifying changes on at least two tracks, rank by track count then sum of abs contrast capped at 18dB per track; break ties with uncapped sum then earliest boundary; at most 8 boundaries, 4s spacing; not section truth",
            "scope":"estimated stems; not voicing, instrument identity, section labels or separation accuracy"}
    tracks={};by_frame=defaultdict(list)
    for k,a in sorted(selected.items()):
        w=a["waveform"];p=sap.safe(Path(root),a["path"])
        sap.need(sap.file_sha(p)==a["sha256"],"activity waveform drift")
        fine=[];coarse=[]
        with sf.SoundFile(str(p)) as f:
            sap.need((f.frames,f.samplerate,f.channels)==(w["frame_count"],w["sample_rate_hz"],w["channels"]),"activity wave geometry")
            sap.need(f.frames==sap.mapped(N,R,f.samplerate),"activity full alignment")
            for lo in range(0,N,R):
                hi=min(N,lo+R);x,y=sap.map_interval(lo,hi,N,R,f.samplerate,f.frames)
                f.seek(x);v=f.read(y-x,dtype="float32",always_2d=True)
                sap.need(len(v)==y-x and np.isfinite(v).all(),"activity samples")
                energy=float(np.square(v,dtype=np.float64).sum())
                fine.append({"start_frame":lo,"end_frame":hi,"sample_values":int(v.size),"rms":math.sqrt(energy/v.size)})
        def aggregate(xs):
            total=sum(z["sample_values"] for z in xs)
            return {"start_frame":xs[0]["start_frame"],"end_frame":xs[-1]["end_frame"],"sample_values":total,
                    "rms":math.sqrt(sum(z["rms"]**2*z["sample_values"] for z in xs)/total)}
        coarse=[aggregate(fine[i:i+4]) for i in range(0,len(fine),4)]
        peak=max(z["rms"] for z in fine)
        floor=max(1e-5,peak*.01)
        changes=[]
        for i in range(2,len(fine)-1):
            left=aggregate(fine[i-2:i]);right=aggregate(fine[i:i+2])
            if left["end_frame"]-left["start_frame"]!=2*R or right["end_frame"]-right["start_frame"]!=2*R:continue
            if max(left["rms"],right["rms"])<max(1e-5,.1*peak):continue
            contrast=20*math.log10(max(floor,right["rms"])/max(floor,left["rms"]))
            if abs(contrast)>=6:
                changes.append({"boundary_frame":right["start_frame"],"start_frame":left["start_frame"],"end_frame":right["end_frame"],
                                "before_rms":left["rms"],"after_rms":right["rms"],"delta_db":contrast,"direction":"RISE" if contrast>0 else "FALL"})
        for z in changes:by_frame[z["boundary_frame"]].append(dict(z,track=k))
        chosen=[]
        for direction in ("RISE","FALL"):
            candidates=sorted((z for z in changes if z["direction"]==direction),key=lambda z:(-abs(z["delta_db"]),z["boundary_frame"]))
            group=[]
            for z in candidates:
                if all(abs(z["boundary_frame"]-v["boundary_frame"])>=4*R for v in group):
                    group.append(z)
                    if len(group)==2:break
            chosen.extend(group)
        tracks[k]={"artifact_id":k,"artifact_sha256":a["sha256"],"peak_one_second_rms":peak,"whole_rms":aggregate(fine)["rms"],
                   "one_second":fine,"four_second":coarse,"selected_changes":sorted(chosen,key=lambda z:z["boundary_frame"])}
    return {"format":"sap-stem-activity/1","recipe":recipe,"recipe_sha256":sap.digest(sap.canonical(recipe)),
            "source_frame_count":N,"sample_rate_hz":R,"tracks":tracks,"boundary_candidates":boundary_candidates(by_frame,R),"acceptedClaims":0}
