"""Local P05 first adaptation, not a SAP seal or production grant."""
import io,json,hashlib
import numpy as np
import sap_v2_contract as c
import scoped_delivery as delivery
from pipeline_v2_qualification import pinned_object
from pipeline_v2_stem_assets import read_region,ROLES
from music_algorithms import acoustic_frames,resampling,vocal_windows

digest=delivery.a.digest
REQUIRED={
 "CAP-R02BI-PITCH@2":"IMPL-R02BI-PITCH@2",
 "CAP-R02BI-TIMBRE@1":"IMPL-R02BI-TIMBRE@1",
 "CAP-P02-RESAMPLING@1":"IMPL-P02-RESAMPLING@1",
 "CAP-P04-CHANNEL@1":"IMPL-P04-CHANNEL@1",
 "CAP-P03-WAVEFORM@1":"IMPL-P03-WAVEFORM@1",
 "CAP-P04-ACOUSTIC-FRAMES@1":"IMPL-P04-ACOUSTIC-FRAMES@1"}
def analyze(root,bundle,anchor,handoff,handoff_sha,binding,binding_sha,negative,negative_sha,start,end,*,authorize,authorize_region,authorize_adaptation):
    blobs=delivery.verify(bundle,anchor,authorize=authorize)
    r=json.loads(blobs["receipt"]);h=pinned_object(handoff,handoff_sha);b=pinned_object(binding,binding_sha)
    c.need(r["stage"]=="demucs" and h["format"]=="audio-kg-p03-consumer-handoff/1" and h["delivery_sha256"]==anchor
           and h["source_sha256"]==r["source_sha256"] and h["clock"]==r["clock"] and h["status"]=="PARTIAL" and h["acceptedClaims"]==0,"P05 P03 handoff")
    c.need(b["format"]=="audio-kg-scoped-module-binding/1" and b["scope"]=="ADAPTATION_EVALUATION_ONLY" and b["acceptedClaims"]==0
           and len(b["modules"])==len(REQUIRED) and {m["capability"]:m["implementation"] for m in b["modules"]}==REQUIRED,"P05 module binding")
    # The exact R02BI evaluation includes both the limited baseline and rejected enhancement.
    c.need(digest(negative)==negative_sha and negative_sha=="69e87325df369984448ca0bbc3548f1365ce8b9d04764cd356bb0ce45df7118d","P05 negative evidence")
    clock=r["clock"];R=clock["sample_rate_hz"];c.bounds(start,end,clock)
    c.need(end is not None and 1<= (end-start)//R<=8 and (end-start)%R==0,"P05 complete seconds")
    c.need(callable(authorize_adaptation) and authorize_adaptation(handoff_sha,binding_sha,negative_sha,r["source_sha256"],start,end) is True,"P05 adaptation authority")
    manifest=blobs["stem_manifest"];mh=digest(manifest)
    activity={};native=None
    for role in ROLES:
        x,m=read_region(manifest,mh,root,role,start,end,authorize=authorize_region)
        q=acoustic_frames.measure(x,R)
        activity[role]={k:(v+start if k in ("start_frame","end_frame") else v).tolist() for k,v in q.items()}
        if role=="vocals":native=x
    y,method=resampling.resample_pcm(native,R,16000,max_bytes=2*1024**2)
    method=dict(method,filter_context="selected native interval; not whole-song filter equivalence")
    rows,descriptors,mask=vocal_windows.observe(y,16000)
    for z in rows:
        z["start_frame"]=start+z["start_frame"]//16000*R
        z["end_frame"]=start+z["end_frame"]//16000*R
    starts=np.asarray([z["start_frame"] for z in rows],dtype="<i8")
    ends=np.asarray([z["end_frame"] for z in rows],dtype="<i8")
    arrays=dict(start_frame=starts,end_frame=ends,f0_hz=np.asarray([z["f0"] or 0 for z in rows],dtype="<f4"),
                voiced_coverage=np.asarray([z["voiced_coverage"] for z in rows],dtype="<f4"),valid=mask)
    def encode(data):
        f=io.BytesIO();np.savez_compressed(f,**data);raw=f.getvalue()
        c.need(len(raw)<=65536,"P05 NPZ cap")
        with np.load(io.BytesIO(raw),allow_pickle=False) as x:
            c.need(set(x.files)==set(data) and all(np.array_equal(x[k],v) and x[k].dtype==v.dtype for k,v in data.items()),"P05 NPZ readback")
        return raw
    pitch=encode(arrays);timbre=encode(dict(start_frame=starts,end_frame=ends,descriptor=descriptors,valid=mask))
    assets={"features/pitch.npz":pitch,"features/timbre.npz":timbre}
    result=c.canonical(dict(format="audio-kg-p05-first-adaptation/1",source_sha256=r["source_sha256"],clock=clock,interval=[start,end],
      delivery_sha256=anchor,handoff_sha256=handoff_sha,binding_sha256=binding_sha,negative_evidence_sha256=negative_sha,
      method=method,activity=activity,vocal_windows=rows,descriptor="24 grouped log-power bins; first 2048 samples; not singer identity",
      arrays={k:dict(sha256=digest(v),bytes=len(v),status="PARTIAL") for k,v in assets.items()},
      missing={"notes":"NOT_RUN","expression":"NOT_RUN","arrangement_changes":"NOT_RUN","singer_asset":"NOT_QUALIFIED","octave_diagnostic":"NOT_SELECTED","harmonic_envelope":"REJECTED"},
      reference_quality="NOT_ASSESSED",status="PARTIAL",production_eligible=False,acceptedClaims=0))
    return result,assets
