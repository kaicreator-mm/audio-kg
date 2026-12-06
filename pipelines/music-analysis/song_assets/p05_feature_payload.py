"""P05 candidate feature payload on already authorized, aligned PCM.

No source reading, authority grant, registry or SAP seal. Caller must bind
source/delivery/recipe and authorize the region before invoking this helper.
"""
import hashlib,io,json
import numpy as np
from music_algorithms import acoustic_frames,stem_energy,resampling,vocal_frames,vocal_contour,local_voicing

ROLES=("vocals","bass","drums","other")

def _npz(arrays):
    f=io.BytesIO();np.savez_compressed(f,**arrays);raw=f.getvalue()
    if len(raw)>65536:raise ValueError("P05 NPZ cap")
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:
        if set(z.files)!=set(arrays) or any(z[k].dtype!=v.dtype or not np.array_equal(z[k],v) for k,v in arrays.items()):
            raise ValueError("P05 NPZ readback")
    return raw

def build(tracks,rate,start,end,*,minimum_rms=0.,voicing_policy=None):
    if (type(rate) is not int or not 8000<=rate<=96000 or type(start) is not int or type(end) is not int
            or not 0<=start<end or not 1<=(end-start)//rate<=8 or (end-start)%rate or set(tracks)!=set(ROLES)):
        raise ValueError("P05 bounded complete native seconds")
    native={}
    for role in ROLES:
        x=np.asarray(tracks[role])
        if x.dtype!=np.dtype("<f4") or x.ndim!=2 or x.shape[1] not in (1,2) or len(x)!=end-start or not np.isfinite(x).all():
            raise ValueError("P05 native PCM")
        native[role]=x
    if len({x.shape for x in native.values()})!=1:raise ValueError("P05 aligned role geometry")
    activity={}
    for role,x in native.items():
        a=acoustic_frames.measure(x,rate)
        activity[role]=[dict(start_frame=int(lo)+start,end_frame=int(hi)+start,rms=float(v),peak=float(p),
                             samples_above_full_scale=int(c),sample_values=int(hi-lo)*x.shape[1])
                        for lo,hi,v,p,c in zip(a["start_frame"],a["end_frame"],a["rms_linear"],a["peak_linear"],a["samples_above_full_scale"])]
    energy=stem_energy.measure(activity,rate,start,end)
    y,method=resampling.resample_pcm(native["vocals"],rate,16000,max_bytes=2*1024**2)
    rows,desc,pv,dv=vocal_frames.observe(y,16000,minimum_rms=minimum_rms,voicing_policy=voicing_policy)
    def clock(v):return vocal_frames.native_support(v,start,end,rate)
    # Analysis coordinates remain distinct from source-native coordinates.
    flat=[];windows=[]
    for row in rows:
        w={k:v for k,v in row.items() if k!="frames"}
        w["native_interval"]=clock([row["start_frame"],row["end_frame"]])
        w["native_descriptor_support"]=clock(row["descriptor_support"])
        windows.append(w)
        for f in row["frames"]:
            g=dict(f,native_interval=clock([f["start_frame"],f["end_frame"]]))
            if f.get("local_voicing") is not None:
                g["native_local_support"]=clock(f["local_voicing"]["interval"])
            flat.append(g)
    contour=vocal_contour.summarize(rows)
    for note in contour["notes"]:note["native_interval"]=clock(note["interval"])
    for run in contour.get("motion",[]):
        if "interval" in run:run["native_interval"]=clock(run["interval"])
    def intervals(values):
        return np.asarray(values,dtype="<i8").reshape(-1,2)
    frames=dict(native_interval=intervals([f["native_interval"] for f in flat]),
                analysis_interval=intervals([[f["start_frame"],f["end_frame"]] for f in flat]),
                f0_hz=np.asarray([f["f0_hz"] or 0 for f in flat],dtype="<f4"),
                valid=np.asarray([f["valid"] for f in flat],dtype=bool),
                raw_f0_hz=np.asarray([f.get("raw_f0_hz",f["f0_hz"]) or 0 for f in flat],dtype="<f4"),
                raw_valid=np.asarray([f.get("raw_valid",f["valid"]) for f in flat],dtype=bool))
    window=dict(native_interval=intervals([w["native_interval"] for w in windows]),
                f0_hz=np.asarray([w["f0"] or 0 for w in windows],dtype="<f4"),
                voiced_coverage=np.asarray([w["voiced_coverage"] for w in windows],dtype="<f4"),valid=pv)
    timbre=dict(native_interval=window["native_interval"],descriptor=desc,valid=dv,
                native_support=intervals([w["native_descriptor_support"] or [-1,-1] for w in windows]))
    assets={"features/pitch-frames.npz":_npz(frames),"features/pitch-windows.npz":_npz(window),"features/timbre.npz":_npz(timbre)}
    result=dict(format="audio-kg-p05-feature-payload-candidate/1",status="PARTIAL",acceptedClaims=0,
                production_eligible=False,native_rate=rate,analysis_rate=16000,native_interval=[start,end],
                reference_quality="NOT_ASSESSED",method=dict(method,filter_context="selected native region"),
                voicing_policy=voicing_policy,minimum_rms=minimum_rms,activity=activity,energy=energy,
                windows=windows,frames=flat,contour=contour,
                arrays={k:dict(bytes=len(v),sha256=hashlib.sha256(v).hexdigest(),status="PARTIAL") for k,v in assets.items()},
                missing=dict(singer_asset="NOT_QUALIFIED",harmonic_envelope="REJECTED",octave_diagnostic="NOT_SELECTED",
                             source_authority="CALLER_REQUIRED",registry_binding="CALLER_REQUIRED",sap_seal="NOT_RUN"))
    return json.dumps(result,sort_keys=True,allow_nan=False,separators=(",",":")).encode(),assets
