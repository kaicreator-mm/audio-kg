"""Source-bound professional acoustic evidence; no inferred lyrics, identity or score."""
import hashlib,json,math
import numpy as np
from .vocal_acoustic_onset import detect,compose
from .vocal_source_filter import describe
from .vocal_swift_f0 import MODEL_SHA256,SwiftPitch

RATE=16000
HOP=256

def digest(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def _sha(s):return isinstance(s,str) and len(s)==64 and all(c in "0123456789abcdef" for c in s)
def _clock(binding,n):
    native=binding.get("native_support")
    if native is None:return {"state":"RELATIVE_ONLY","rate":RATE,"length_samples":n}
    a,b,r=(native[k] for k in ("start","end_exclusive","rate"))
    if not all(type(k)==int for k in (a,b,r)) or not 0<=a<b or not 1<=r<=384000:
        raise ValueError("invalid native support")
    # Exact rational mapping; at most one output sample of rounding error.
    if abs((b-a)*RATE-n*r)>=r:raise ValueError("native duration mismatch")
    return {"state":"NATIVE_SUPPORT_BOUND","rate":RATE,"length_samples":n,
            "native_start":a,"native_end_exclusive":b,"native_rate":r,
            "mapping":"native_start + relative_sample * native_rate / 16000"}

def build(pcm,binding,model,*,fixture=False):
    if not fixture and type(model) is not SwiftPitch:raise ValueError("actual SwiftPitch required; fixture must be explicit")
    x=np.asarray(pcm,dtype="<f4")
    if x.ndim!=1 or not 1024<=len(x)<=480000 or not np.isfinite(x).all() or float(np.max(abs(x)))>1:raise ValueError("invalid normalized PCM")
    if not isinstance(binding.get("clip_id"),str) or not binding["clip_id"] or binding.get("role") not in ("solo_dev","estimated_vocals","estimated_residual"):
        raise ValueError("invalid role")
    for k in ("source_sha256","role_sha256","pcm_sha256"):
        if not _sha(binding.get(k)):raise ValueError("invalid digest")
    if digest(x.tobytes())!=binding["pcm_sha256"]:raise ValueError("PCM digest mismatch")
    clock=_clock(binding,len(x))
    r=model.infer(x)
    if r.get("model_sha256")!=MODEL_SHA256 or r.get("sample_rate")!=RATE:raise ValueError("unbound detector")
    rows=r["rows"];conf=r["confidence"];raw=r["raw_pitch_hz"]
    if not 1<=len(rows)<=2048 or len(rows)!=len(conf) or len(rows)!=len(raw):raise ValueError("invalid detector lengths")
    if any(type(t)!=int or not 0<=t<len(x) or h is None or not math.isfinite(h) or h<0 for t,h in rows):
        raise ValueError("invalid detector clock/pitch")
    if any(not math.isfinite(c) or not 0<=c<=1 or not math.isfinite(f) or f<=0 or h!=(f if c>=.5 else 0.) for (_,h),c,f in zip(rows,conf,raw)):
        raise ValueError("invalid detector confidence")
    onsets=detect(x);z=compose(rows,onsets);regions=[];voiced=sum(h>0 for _,h in rows)
    if sum(q["frames"] for q in z["regions"])!=voiced:raise ValueError("partition mismatch")
    prefix=digest(canonical({"binding":binding,"clock":clock,"model":MODEL_SHA256,"fixture":fixture}))[:24]
    for i,q in enumerate(z["regions"]):
        a,b=q["start_sample"],q["last_sample"]
        if b-a!=(q["frames"]-1)*HOP or not 0<=a<=b<len(x):raise ValueError("region support")
        mid=(a+b)//2
        # Use only full cepstral frames within region center support, no padding.
        env=describe(x[mid-1024:mid+1024]) if a<=mid-1024 and mid+1023<=b else None
        regions.append({"id":f"{prefix}:region:{i}","start_center":a,"last_center":b,
            "frames":q["frames"],"median_pitch_hz":q["median_pitch_hz"],"modulation_windows":q["modulation_windows"],
            "envelope":{"state":"MEASURED" if env is not None else "UNAVAILABLE","center_sample":mid if env is not None else None,"measurement":env}})
    boundaries=[dict(q,id=f"{prefix}:boundary:{i}") for i,q in enumerate(z["boundary_evidence"])]
    onset_evidence=[dict(q,id=f"{prefix}:onset:{i}") for i,q in enumerate(onsets)]
    out={"format":"audio-kg-professional-vocal-evidence/1","id":prefix,"source":dict(binding),"clock":clock,
         "pitch":{"model_sha256":MODEL_SHA256,"inference":"FIXTURE_NOT_MODEL_INFERENCE" if fixture else "PINNED_SWIFTF0",
                  "frames":len(rows),"voiced_frames":voiced,"threshold":.5,"confidence_calibrated":False},
         "regions":regions,"boundaries":boundaries,"onset_evidence":onset_evidence,"rejected_onsets":z["rejected_onsets"],
         "unknown":{"identity":"NOT_ASSESSED","lyrics":"NOT_AVAILABLE","phonemes":"NOT_AVAILABLE","note_truth":"NOT_ASSESSED","hsmm":"NOT_RUN_NO_SEQUENCE_AND_EMISSIONS"},
         "claim_scope":"SYNTHETIC_FIXTURE_ONLY" if fixture else "DESCRIPTIVE_CANDIDATE_EVIDENCE_ONLY",
         "binding_scope":"PCM_DIGEST_VERIFIED; ORIGINAL_SOURCE_AND_ROLE_DIGESTS_REQUIRE_CALLER_VERIFICATION",
         "consumer_rules":["Cite evidence IDs and sample support for measurable statements.",
            "Do not infer human source, lyrics, note count or physiology from pitch or spectral measurements alone.",
            "Treat region boundaries as hypotheses and modulation windows as overlapping.",
            "Do not claim independent accuracy or calibrated confidence."]}
    canonical(out)
    return out
