"""Report measurable candidate inputs separately from independent reference requirements."""
import math,re
from . import observation
from .targets import present
HEX=re.compile("[a-f0-9]{64}")
def num(v):return type(v) in (int,float) and math.isfinite(v)
def span(v,a="start_s",b="end_s"):
    return isinstance(v,dict) and num(v.get(a)) and num(v.get(b)) and 0<=v[a]<v[b]
def nonempty_valid(seq,check):
    return isinstance(seq,list) and bool(seq) and all(check(x) for x in seq)
def asr_language(stage,p):
    import language_profile as lp
    return next(k for k,v in lp.LANGUAGES.items() if (p['language']==v[0] if stage=='asr_whisper' else p['target_language']==v[1]))
def available(observations,content_sha=None,profile=None):
    found={}
    def add(name,stage,identity,facts):found.setdefault(name,[]).append({"stage":stage,"identity":identity,"facts":facts})
    if isinstance(content_sha,str) and HEX.fullmatch(content_sha):add("content_identity",None,content_sha,{"sha256":content_sha})
    for stage,r in observations.items():
        p=r["payload"];i=r["identity"]
        if not isinstance(i,str) or not HEX.fullmatch(i):continue
        try:observation.validate(stage,p,profile)
        except (ValueError,KeyError,TypeError):continue
        # Candidate presence is not reference correctness. Only explicitly supported
        # fields are mapped; absence of other fields is never silently assumed.
        if stage=="vocal_pitch":
            if nonempty_valid(p.get("frames"),lambda v:isinstance(v,list) and len(v)==3 and all(num(x) for x in v) and v[0]>=0 and 65<=v[1]<=1200 and v[2]>=.005):add("pitch_frames",stage,i,{"count":len(p["frames"]),"min_hz":min(v[1] for v in p["frames"]),"max_hz":max(v[1] for v in p["frames"])})
            if nonempty_valid(p.get("note_candidates"),lambda v:span(v) and type(v.get("midi")) is int):add("note_candidates",stage,i,{"count":len(p["note_candidates"]),"min_midi":min(v["midi"] for v in p["note_candidates"]),"max_midi":max(v["midi"] for v in p["note_candidates"])})
        elif stage.startswith("asr_"):
            segments=p.get("segments")
            if isinstance(segments,list) and segments and all(isinstance(s,dict) and num(s.get("start")) and num(s.get("end")) and 0<=s["start"]<=s["end"] and isinstance(s.get("text"),str) for s in segments) and any(s["text"].strip() and s["start"]<s["end"] for s in segments):add("transcript",stage,i,{"count":sum(bool(s["text"].strip()) and s["start"]<s["end"] for s in segments),"time_kind":p["time_kind"],"language":asr_language(stage,p)})
        elif stage=="harmony_structure":
            if p.get("status")!="NEAR_SILENCE" and nonempty_valid(p.get("chord_windows"),lambda v:span(v) and "label" in v and (v["label"] is None or isinstance(v["label"],str))) and any(v["label"] for v in p["chord_windows"]):add("chord_candidates",stage,i,{"count":sum(w["label"] is not None for w in p["chord_windows"]),"model":"WESTERN_12TET_TRIAD_CANDIDATE_ONLY"})
        elif stage=="production":
            if any(num(p.get(k)) and p[k]>=(1-1e-8 if k=="crest_factor" else 0) for k in ("crest_factor","one_second_rms_p10_p90_db")):add("level_proxies",stage,i,{"crest_factor":p["crest_factor"],"one_second_rms_p10_p90_db":p["one_second_rms_p10_p90_db"]})
        elif stage=="separation":
            stems=p.get("stems")
            if isinstance(stems,dict) and set(stems)=={"vocals","bass","drums","other"} and all(isinstance(x,str) and HEX.fullmatch(x) for x in stems.values()):add("estimated_stems",stage,i,{"categories":sorted(stems)})
        elif stage=="arrangement":
            stems=p.get("stems")
            if isinstance(stems,dict) and set(stems)=={"vocals","bass","drums","other"} and all(isinstance(x,dict) and num(x.get("rms")) and x["rms"]>=0 for x in stems.values()):add("stem_activity",stage,i,{"categories":sorted(stems)})
    return found

def claim_conditions(claim,found):
    spec=claim["semantic"]
    # Unknown observation types are explicitly unmeasured, not rejected as false.
    inputs=[{"kind":k,"state":"CANDIDATE_PRESENT" if present(found,k) else "UNMEASURED_OR_UNAVAILABLE","bindings":found.get(k,[])} for k in spec["candidate_inputs"]]
    return {"candidate_inputs":inputs,"reference_conditions":[{"kind":k,"state":"INDEPENDENT_REFERENCE_REQUIRED"} for k in spec["reference_conditions"]],
            "typed_contract":spec["typed_contract"],"scope":claim["scope"],"missing_candidate_inputs":[x["kind"] for x in inputs if x["state"]!="CANDIDATE_PRESENT"],"admission":"NONE"}

def for_rule(observations,stage,content_sha,profile=None):
    """Do not satisfy one backend's transcript requirement using another backend."""
    selected=dict(observations)
    if stage and (stage.startswith("asr_") or stage.startswith("association_")):
        backend=stage.split("_",1)[1]
        selected={n:r for n,r in observations.items() if not n.startswith(("asr_","association_")) or n in ("asr_"+backend,"association_"+backend)}
    return available(selected,content_sha,profile)
