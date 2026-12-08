"""P04 bounded adaptation evaluator. No new production eligibility or dispatch.

Uses already prepared/resampled P02 assets, not a fresh decode. All numerical
algorithms live in music_algorithms; this adapter owns native coordinates.
"""
import json
import numpy as np
import sap
import sap_v2_contract as c
import pipeline_v2_pcm as pcm
from music_algorithms import channel,features,periodicity,rhythm,harmony,recurrence

REQUIRED={"CAP-R02AI-FEATURES@1":"IMPL-R02AI-FEATURES@1",
          "CAP-R02AI-PERIODICITY@1":"IMPL-R02AI-PERIODICITY@1",
          "CAP-R02AI-RHYTHM@1":"IMPL-R02AI-RHYTHM@1",
          "CAP-R02AI-HARMONY@1":"IMPL-R02AI-HARMONY@1",
          "CAP-P04-CHANNEL@1":"IMPL-P04-CHANNEL@1","CAP-P04-RECURRENCE@1":"IMPL-P04-RECURRENCE@1"}
def route_choice(clock,beats,peaks,allowed_route=None):
    """Route selection happens before chord inference. Historical callers
    retain automatic selection; a fixed-only admission never executes an
    unadmitted beat-synchronous chord calculation."""
    c.need(allowed_route in (None,"FIXED_CQT_CANDIDATE"),"mix route admission")
    choice=rhythm.choose(clock,beats,peaks)
    if allowed_route=="FIXED_CQT_CANDIDATE" and choice["route"]!=allowed_route:
        r,n=clock["sample_rate_hz"],clock["frame_count"]
        bounds=list(range(0,n,2*r))+[n]
        choice=dict(choice,route=allowed_route,reason="FIXED_ONLY_ADMISSION",windows=[list(x) for x in zip(bounds,bounds[1:])])
    return choice

def analyze(root,path,prepared,prepared_sha,resampled,resampled_sha,source,start,end,binding,binding_sha,*,
            authorize_source,authorize_adaptation,allowed_route=None,whole_song=False):
    c.need(allowed_route in (None,"FIXED_CQT_CANDIDATE"),"mix route admission")
    c.need(c.pin(binding_sha) and pcm.digest(binding)==binding_sha,"mix binding pin")
    b=json.loads(binding);c.need(b["format"]=="audio-kg-scoped-module-binding/1" and b["scope"]=="ADAPTATION_EVALUATION_ONLY"
           and {m["capability"]:m["implementation"] for m in b["modules"]}==REQUIRED,"mix module selection")
    c.need(callable(authorize_adaptation) and authorize_adaptation(binding,source,start,end) is True,"mix adaptation authority")
    obj=json.loads(prepared);clock=obj["clock"];R=clock["sample_rate_hz"];N=clock["frame_count"]
    c.need(type(whole_song) is bool and type(start) is int and type(end) is int and 0<=start<end<=N and
           4*R<=end-start and ((start==0 and end==N and end<=360*R) if whole_song else end-start<=30*R),
           "mix bounded native interval")
    x,m=pcm.region(root,resampled,resampled_sha,prepared,prepared_sha,source,path,start,end,authorize=authorize_source)
    S=m["target_rate_hz"];c.need(S==22050,"mix feature recipe rate")
    mono,projection=channel.mean_mono(x)
    def back(frame):
        return start if frame==0 else end if frame==len(x) else min(end,max(start,sap.mapped(m["target_start_frame"]+frame,S,R)))
    result=dict(format="audio-kg-v2-mix-adaptation/1",scope="ADAPTATION_EVALUATION_ONLY",source_sha256=source["content_sha256"],
                prepared_sha256=prepared_sha,resampled_sha256=resampled_sha,binding_sha256=binding_sha,
                clock=clock,interval=[start,end],resampling_mapping=m,projection=projection,
                decoded_quality=obj["quality"],beats=[],chords=[],structure={"state":"NOT_ASSESSED","reason":"no qualified section reference; stem structure belongs to P05"},
                acceptedClaims=0)
    ratio=projection["retained_energy_ratio"]
    if ratio is not None and ratio<.1:
        result.update(status="PARTIAL",reason="MONO_CANCELLATION",route=None,feature=None,periodicity=[])
        return c.canonical(result)
    chroma,beats,hop=features.observe(mono,S)
    peaks=periodicity.candidates(x,S)
    choice=route_choice(dict(sample_rate_hz=S,frame_count=len(x),source_channels=1),beats,peaks,allowed_route)
    rows=[]
    for a,z,label in harmony.predict_chords(chroma,choice["windows"],hop):
        lo,hi=back(a),back(z);c.need(lo<hi,"mix mapped window collapsed")
        rows.append(dict(start_frame=lo,end_frame=hi,label=None if label is None else list(label),
                         state="ABSTAIN" if label is None else "CANDIDATE"))
    c.need(rows[0]["start_frame"]==start and rows[-1]["end_frame"]==end
           and all(a["end_frame"]==z["start_frame"] for a,z in zip(rows,rows[1:])),"mix mapped coverage")
    structure=recurrence.observe(chroma,S,hop,len(x))
    # Convert every observation to original source frames, including interval ends.
    for z in structure["blocks"]:z["interval"]=[back(v) for v in z["interval"]]
    for z in structure["boundaries"]:z["frame"]=back(z["frame"])
    for z in structure["repetition_pairs"]:
        z["a"]=[back(v) for v in z["a"]];z["b"]=[back(v) for v in z["b"]]
    structure["analysis_block_frames"]=structure.pop("block_frames")
    structure["analysis_rate_hz"]=S
    result["structure"]=structure
    result.update(status="OBSERVED",reason=choice["reason"],route=choice["route"],periodicity=peaks,
                  beats=sorted(set(back(v) for v in beats if back(v)<end)),chords=rows,
                  feature=dict(rate=S,hop_frames=hop,shape=list(chroma.shape),sha256=pcm.digest(np.ascontiguousarray(chroma).tobytes()),
                               dtype=str(chroma.dtype)),beat_truth="NOT_ASSESSED",chord_truth="NOT_ASSESSED")
    return c.canonical(result)
