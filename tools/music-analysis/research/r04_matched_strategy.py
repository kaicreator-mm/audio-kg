"""R04 matched fixed/adaptive chord experiment using actual P02/R02AI/P04 assets.

Not a production decision. One shared CQT; an unqualified beat route is
not executed. Candidate coverage is not independent musical accuracy.
"""
import hashlib,json,time
import numpy as np
import sap
import sap_v2_contract as c
import pipeline_v2_prepare as prepare
import pipeline_v2_intent as intent
from music_algorithms import channel,features,periodicity,rhythm,harmony,resampling

RATE=22050
SECONDS=20
def sha(raw):return hashlib.sha256(raw).hexdigest()
def _coverage(rows,n):
    c.need(rows and rows[0][0]==0 and rows[-1][1]==n and
           all(a[1]==b[0] for a,b in zip(rows,rows[1:])),"R04 contiguous comparison")
    labeled=sum(b-a for a,b,v in rows if v is not None)
    return dict(windows=len(rows),labeled_windows=sum(v is not None for a,b,v in rows),
                labeled_frames=labeled,total_frames=n,coverage=labeled/n)

def compare(chroma,beats,peaks,n,hop):
    """Pure thin comparison of existing candidate window strategies."""
    c.need(type(n) is int and 4*RATE<=n<=30*RATE and hop==512,"R04 shared feature geometry")
    clock=dict(sample_rate_hz=RATE,frame_count=n,source_channels=1)
    fixed=[list(z) for z in zip(list(range(0,n,2*RATE)),list(range(0,n,2*RATE))[1:]+[n])]
    t=time.monotonic()
    baseline=harmony.predict_chords(chroma,fixed,hop)
    baseline_seconds=time.monotonic()-t
    t=time.monotonic();choice=rhythm.choose(clock,beats,peaks)
    trigger_seconds=time.monotonic()-t
    eligible=choice["route"]=="BEAT_SYNC_CQT"
    adaptive=baseline
    supplement_seconds=0.
    if eligible:
        t=time.monotonic()
        adaptive=harmony.predict_chords(chroma,choice["windows"],hop)
        supplement_seconds=time.monotonic()-t
    # Compare time-weighted labels (including abstention), not window counts.
    i=j=disagreement=0
    while i<len(baseline) and j<len(adaptive):
        a,b,v=baseline[i];x,y,w=adaptive[j];length=min(b,y)-max(a,x)
        c.need(length>0,"R04 aligned overlap")
        if v!=w:disagreement+=length
        if b<=y:i+=1
        if y<=b:j+=1
    c.need(i==len(baseline) and j==len(adaptive),"R04 overlap coverage")
    return dict(fixed=_coverage(baseline,n),adaptive=_coverage(adaptive,n),
        fixed_enhanced=_coverage(adaptive,n) if eligible else None,
        fixed_enhanced_status="SCOPED_CANDIDATE" if eligible else "NOT_ASSESSED_NO_ELIGIBLE_ROUTE",
        route=choice["route"],reason=choice["reason"],supplement_executed=eligible,
        reused_fixed=not eligible,disagreement_frames=disagreement,
        beat_truth="NOT_ASSESSED",chord_truth="NOT_ASSESSED",trigger_accuracy="NOT_ASSESSED",
        fixed_seconds=baseline_seconds,trigger_seconds=trigger_seconds,supplement_seconds=supplement_seconds,
        acceptedClaims=0)

def analyze(path,source,*,authorize):
    """One actual native decode, full-stream resampling, matched first 20s."""
    t=time.monotonic()
    raw,x=prepare.prepare(path,source,duration="long-360",authorize=authorize)
    obj=prepare.verify_pcm(raw,x,sha(raw),source);clock=obj["clock"]
    end=min(clock["frame_count"],SECONDS*clock["sample_rate_hz"])
    y,method=resampling.resample_pcm(x,clock["sample_rate_hz"],RATE)
    a,b=sap.map_interval(0,end,clock["frame_count"],clock["sample_rate_hz"],RATE,len(y))
    region=y[a:b];mono,projection=channel.mean_mono(region)
    prep_seconds=time.monotonic()-t
    c.need(len(mono)>=4*RATE,"R04 bounded interval")
    if projection["retained_energy_ratio"] is not None and projection["retained_energy_ratio"]<.1:
        return dict(status="PARTIAL_MONO_CANCELLATION",source_sha256=source["content_sha256"],
            clock=clock,interval=[0,end],projection=projection,prep_seconds=prep_seconds,acceptedClaims=0)
    t=time.monotonic()
    chroma,beats,hop=features.observe(mono,RATE)
    peaks=periodicity.candidates(region,RATE)
    feature_seconds=time.monotonic()-t
    result=compare(chroma,beats,peaks,len(mono),hop)
    return dict(status="OBSERVED",source_sha256=source["content_sha256"],clock=clock,interval=[0,end],
        prepared_sha256=sha(raw),resample_method_sha256=sha(c.canonical(method)),
        native_pcm_sha256=obj["native"]["decoded_pcm_sha256"],projection=projection,
        target_interval=[a,b],rate=RATE,feature_sha256=sha(np.ascontiguousarray(chroma).tobytes()),
        feature_shape=list(chroma.shape),beat_candidates=len(beats),shared_feature_calls=1,
        prep_seconds=prep_seconds,feature_seconds=feature_seconds,comparison=result,acceptedClaims=0)

def validate(z,source_sha):
    if not isinstance(z,dict) or z.get("source_sha256")!=source_sha or z.get("acceptedClaims")!=0:return False
    if z.get("status")=="PARTIAL_MONO_CANCELLATION":return True
    if z.get("status")!="OBSERVED" or z.get("shared_feature_calls")!=1:return False
    v=z["comparison"];n=z["target_interval"][1]-z["target_interval"][0]
    if any(v[k]["total_frames"]!=n or not 0<=v[k]["labeled_frames"]<=n for k in ("fixed","adaptive")):return False
    if not 0<=v["disagreement_frames"]<=n:return False
    if v["beat_truth"]!="NOT_ASSESSED" or v["chord_truth"]!="NOT_ASSESSED" or v["trigger_accuracy"]!="NOT_ASSESSED":return False
    if not v["supplement_executed"]:
        return v["fixed"]==v["adaptive"] and v["disagreement_frames"]==0 and v["fixed_enhanced"] is None and v["reused_fixed"]
    return v["route"]=="BEAT_SYNC_CQT" and v["fixed_enhanced"]==v["adaptive"] and not v["reused_fixed"]
