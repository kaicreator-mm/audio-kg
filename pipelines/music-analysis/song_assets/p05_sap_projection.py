"""P05 candidate -> existing SAP role assets; no publish or rights grant."""
import hashlib, io, json, re
import numpy as np
from jsonschema import Draft202012Validator
from song_assets.p05_feature_payload import _npz

def digest(x):return hashlib.sha256(x).hexdigest()

def project(raw,assets,*,payload_sha,source_sha,clock,provenance_id,record_schema,authorize):
    z=json.loads(raw)
    if digest(raw)!=payload_sha or not re.fullmatch("[0-9a-f]{64}",source_sha) or authorize(source_sha,payload_sha,clock,z["native_interval"]) is not True:
        raise ValueError("P05 projection authority")
    if z["format"]!="audio-kg-p05-feature-payload-candidate/1" or z["status"]!="PARTIAL" or z["acceptedClaims"]!=0 or z["production_eligible"] is not False:
        raise ValueError("P05 payload scope")
    R=clock["sample_rate_hz"];N=clock["frame_count"];a,b=z["native_interval"]
    if R!=z["native_rate"] or not 0<=a<b<=N or (b-a)%R:raise ValueError("P05 projection clock")
    if set(assets)!=set(z["arrays"]):raise ValueError("P05 inventory")
    for k,v in assets.items():
        if digest(v)!=z["arrays"][k]["sha256"] or len(v)!=z["arrays"][k]["bytes"]:raise ValueError("P05 asset bytes")
    def read(k):
        with np.load(io.BytesIO(assets[k]),allow_pickle=False) as f:return {n:f[n] for n in f.files}
    w=read("features/pitch-windows.npz");t=read("features/timbre.npz");f=read("features/pitch-frames.npz")
    windows=z["windows"];frames=z["frames"];activity=z["activity"];count=(b-a)//R
    interval=np.array([[a+i*R,a+(i+1)*R] for i in range(count)],dtype="<i8")
    if len(windows)!=count or len(frames)!=count*28 or not np.array_equal(w["native_interval"],interval) or not np.array_equal(t["native_interval"],interval):
        raise ValueError("P05 window geometry")
    for arr,expected in [(w["valid"],[v["pitch_valid"] for v in windows]),(t["valid"],[v["descriptor_valid"] for v in windows]),(f["valid"],[v["valid"] for v in frames]),(f["raw_valid"],[v.get("raw_valid",v["valid"]) for v in frames])]:
        if arr.dtype!=np.bool_ or not np.array_equal(arr,expected):raise ValueError("P05 masks")
    if np.any(f["valid"]&~f["raw_valid"]):raise ValueError("P05 added pitch")
    for arr,expected in [(f["f0_hz"],[v["f0_hz"] or 0 for v in frames]),(f["raw_f0_hz"],[v.get("raw_f0_hz",v["f0_hz"]) or 0 for v in frames]),(w["f0_hz"],[v["f0"] or 0 for v in windows])]:
        if arr.dtype!=np.float32 or not np.array_equal(arr,np.asarray(expected,dtype="<f4")):raise ValueError("P05 pitch values")
    if not np.array_equal(f["native_interval"],[v["native_interval"] for v in frames]) or not np.array_equal(f["analysis_interval"],[[v["start_frame"],v["end_frame"]] for v in frames]):
        raise ValueError("P05 frame geometry")
    if t["descriptor"].shape!=(count,24) or not np.isfinite(t["descriptor"]).all() or np.any(t["descriptor"][~t["valid"]]) or np.any(t["native_support"][~t["valid"]]!=-1):
        raise ValueError("P05 descriptor values")
    for i,v in enumerate(windows):
        if v["native_interval"]!=interval[i].tolist() or t["native_support"][i].tolist()!=(v["native_descriptor_support"] or [-1,-1]):
            raise ValueError("P05 support binding")
        if t["valid"][i] and not any(q["valid"] and q["native_interval"]==v["native_descriptor_support"] for q in frames[28*i:28*(i+1)]):
            raise ValueError("P05 descriptor support")
    # One-second window observations with matching measured window RMS;
    # dense F0 remains separately indexed.
    pitch=dict(frame=(interval[:,0]+R//2).astype("<i8"),hz=w["f0_hz"],valid=w["valid"],
               rms=np.asarray([v["rms"] for v in activity["vocals"]],dtype="<f4"),
               native_interval=interval,voiced_coverage=w["voiced_coverage"])
    if pitch["rms"].shape!=(count,) or not np.isfinite(pitch["rms"]).all() or np.any(pitch["rms"]<0) or np.any(pitch["hz"][~pitch["valid"]]!=0) or np.any(pitch["hz"][pitch["valid"]]<=0):
        raise ValueError("P05 pitch contract")
    validator=Draft202012Validator(record_schema)
    events={}
    def event(kind,track,i,lo,hi,state,value,flags):
        if not a<=lo<hi<=b:raise ValueError("P05 event time")
        v=dict(record_type="event",id=f"p05-{kind}-{track}-{a}-{i}",track=track,kind=kind,start_frame=lo,end_frame=hi,state=state,provenance_id=provenance_id,value=value,quality_flags=flags)
        validator.validate(v);events.setdefault(kind,[]).append(v)
    for i,n in enumerate(z["contour"]["notes"]):
        event("note","vocals",i,*n["native_interval"],"CANDIDATE",dict(midi=n["midi"],f0_hz=None,velocity=None,pitch_curve_asset_id=None),["HOP_CELL_NOT_ANNOTATED_BOUNDARY","REFERENCE_NOT_ASSESSED"])
    for role,rows in sorted(activity.items()):
        for i,v in enumerate(rows):
            event("activity",role,i,v["start_frame"],v["end_frame"],"MEASURED",dict(rms=v["rms"],label=None),["ESTIMATED_STEM","REFERENCE_NOT_ASSESSED"])
    out={"features/pitch.npz":_npz(pitch),"features/timbre.npz":assets["features/timbre.npz"],"features/pitch-frames.npz":assets["features/pitch-frames.npz"],"evidence/p05-payload.json":raw}
    for kind,rows in events.items():out["events/"+("notes" if kind=="note" else "activity")+".jsonl"]=b"".join(json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n" for v in rows)
    return out,events
