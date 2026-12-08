"""R2 C01 candidate exchange: schema, semantic checks, explicit legacy migration.
No transport, canonical SAP import, independent truth, or permission grant.
"""
import copy
import math
from jsonschema import Draft202012Validator
from r03q_combined import DIMENSIONS, load, sha
from sap_v2_contract import need

FORMAT = "audio-kg-gemini-semantic-exchange/2"
LEGACY = "audio-kg-gemini-semantic-pilot/1"
MODULES = ("EvidenceAssessment", "AlgorithmFeedback", "FeatureRequest",
           "ToolRecommendation", "PromptFeedback", "ValidationProposal", "LearningCandidates")
CONF = ("HIGH", "MEDIUM", "LOW", "UNASSESSED")
KINDS = ("AUDIO_OBSERVATION", "TECHNICAL_MEASUREMENT", "TECHNICAL_CANDIDATE",
         "PROFESSIONAL_INFERENCE", "SUBJECTIVE_EVALUATION")

def obj(**props):
    return {"type":"object", "properties":props, "required":list(props), "additionalProperties":False}

def arr(item, cap=256):
    return {"type":"array", "items":item, "maxItems":cap}

def enum(*values):
    return {"enum":list(values)}

S = {"type":"string", "minLength":1}
TEXT = {"type":"string"}
NULLTEXT = {"type":["string","null"]}
SS = arr(S)

def pin(v):
    return isinstance(v,str) and len(v)==64 and all(c in "0123456789abcdef" for c in v)

def clock_duration(clock):
    need(clock.get("kind")=="DECODED_SOURCE_FRAME" and clock.get("interval_semantics")=="HALF_OPEN","native clock")
    n,r=clock["frame_count"],clock["sample_rate_hz"]
    need(type(n) is int and type(r) is int and n>0 and r>0,"clock dimensions")
    return round(n/r,6)

def schema(task_id, source_sha, request_sha, clock):
    """A deterministic per-request schema; request SHA refers to a pre-schema request anchor.
    Transport manifest/schema pins and authorization are C04/C02 responsibilities.
    """
    need(isinstance(task_id,str) and bool(task_id.strip()) and pin(source_sha) and pin(request_sha),"request identity")
    d=clock_duration(clock)
    interval={"type":"array","minItems":2,"maxItems":2,"items":{"type":"number","minimum":0,"maximum":d}}
    opt={"anyOf":[interval,{"type":"null"}]}
    finding=obj(id=S,claim=S,kind=enum(*KINDS),interval_s=opt,evidence_ids=SS,
                audio_cue=NULLTEXT,confidence=enum(*CONF),limitations=SS,alternative=NULLTEXT)
    dim=obj(status=enum("OBSERVED","PARTIAL","NOT_ASSESSED","NOT_APPLICABLE"),
            summary=TEXT,findings=arr(finding,6),missing=SS)
    dims=obj(**{k:dim for k in DIMENSIONS});dims["required"]=[]
    feedback=obj(id=S,target=S,issue=S,evidence_ids=SS,interval_s=opt,
                 proposal=S,priority=enum("P0","P1","P2"),test=S,
                 finding_ids=SS,limitations=SS)
    group=obj(status=enum("CANDIDATE","NOT_ASSESSED","NOT_APPLICABLE"),
              items=arr(feedback,10),reason=NULLTEXT)
    root=obj(format={"const":FORMAT},pilot_id={"const":task_id},source_sha256={"const":source_sha},
      request_sha256={"const":request_sha},status=enum("COMPLETE_CANDIDATE","PARTIAL_CANDIDATE","BLOCKED_SOURCE_ACCESS"),
      access=obj(audio=enum("FULL_AUDIO_ANALYZED","PARTIAL_AUDIO_ANALYZED","NOT_ACCESSED"),
                 analyzed_intervals_s=arr(interval),files_read=SS,limitations=SS),
      model_reported=NULLTEXT,language=obj(language=NULLTEXT,confidence=enum(*CONF),notes=TEXT),
      dimensions=dims,sections=arr(obj(id=S,interval_s=interval,label=S,reason=S,confidence=enum(*CONF[:3])),20),
      lyrics=arr(obj(interval_s=interval,original=NULLTEXT,zh_meaning=NULLTEXT,confidence=enum(*CONF),uncertain=SS),120),
      adaptation=arr(obj(type=enum("COVER","TRANSPOSITION","REARRANGEMENT","CROSS_LANGUAGE","PRODUCTION"),
                         action=S,interval_s=opt,evidence_ids=SS,prerequisites=SS,tradeoff=S,validation=S),4),
      candidate_relations=arr(obj(subject=S,predicate=S,object=S,finding_ids=SS,evidence_ids=SS,status={"const":"CANDIDATE"},limitations=SS),50),
      conflicts=arr(finding,12),feedback=obj(**{k:group for k in MODULES}),
      quality=obj(independent_accuracy={"const":"NOT_ASSESSED"},rights={"const":"UNKNOWN"},acceptedClaims={"const":0},limitations=SS))
    root["$schema"]="https://json-schema.org/draft/2020-12/schema"
    root["allOf"]=[
      {"if":{"properties":{"status":{"const":"BLOCKED_SOURCE_ACCESS"}}},
       "then":{"properties":{"dimensions":{"maxProperties":0},"sections":{"maxItems":0},
        "lyrics":{"maxItems":0},"adaptation":{"maxItems":0},"candidate_relations":{"maxItems":0},
        "conflicts":{"maxItems":0},"access":{"properties":{"audio":{"const":"NOT_ACCESSED"},"analyzed_intervals_s":{"maxItems":0}}}}}},
      {"if":{"properties":{"status":{"enum":["COMPLETE_CANDIDATE","PARTIAL_CANDIDATE"]}}},
       "then":{"properties":{"dimensions":{"required":list(DIMENSIONS)},
        "access":{"properties":{"audio":{"enum":["FULL_AUDIO_ANALYZED","PARTIAL_AUDIO_ANALYZED"]},"analyzed_intervals_s":{"minItems":1}}}}}},
      {"if":{"properties":{"status":{"const":"COMPLETE_CANDIDATE"}}},
       "then":{"properties":{"access":{"properties":{"audio":{"const":"FULL_AUDIO_ANALYZED"}}}}}}]
    Draft202012Validator.check_schema(root)
    return root

def _decode(raw, expected_sha, max_bytes):
    need(type(max_bytes) is int and max_bytes>0 and isinstance(raw,bytes) and 0<len(raw)<=max_bytes,"response byte bound")
    need(pin(expected_sha) and sha(raw)==expected_sha,"response pin")
    return load(raw)

def _validate(z, spec):
    # Do not leak private text in validation exceptions.
    need(Draft202012Validator(spec).is_valid(z),"exchange schema mismatch")

def _semantic(z, clock, evidence_ids, legacy_feedback=()):
    n,r=clock["frame_count"],clock["sample_rate_hz"]
    supplied=list(evidence_ids)
    need(all(isinstance(x,str) and x.strip() for x in supplied) and len(set(supplied))==len(supplied),"evidence inventory")
    known=set(supplied)
    need(type(z["quality"]["acceptedClaims"]) is int and z["quality"]["acceptedClaims"]==0,"no accepted claims")
    checked=refs=0
    def span(iv):
        nonlocal checked
        if iv is None:return None
        a,b=iv
        need(all(type(x) in (int,float) and math.isfinite(x) for x in iv) and 0<=a<b<=clock_duration(clock),"time range")
        lo,hi=round(a*r),round(b*r)
        need(0<=lo<hi<=n,"native frame range")
        checked+=1
        return lo,hi
    coverage=[]
    for iv in z["access"]["analyzed_intervals_s"]:
        coverage.append(span(iv))
    coverage.sort()
    union=[]
    for lo,hi in coverage:
        if union and lo<=union[-1][1]:union[-1][1]=max(hi,union[-1][1])
        else:union.append([lo,hi])
    audio=z["access"]["audio"]
    if audio=="FULL_AUDIO_ANALYZED":need(union==[[0,n]],"declared full coverage gap")
    elif audio=="PARTIAL_AUDIO_ANALYZED":need(bool(union) and union!=[[0,n]],"declared partial coverage")
    else:need(not union,"blocked coverage")
    findings=[f for dim in z["dimensions"].values() for f in dim["findings"]]+z["conflicts"]
    fids=[f["id"] for f in findings]
    sids=[s["id"] for s in z["sections"]]
    need(len(set(fids+sids))==len(fids+sids),"duplicate finding or section id")
    def check_refs(x):
        nonlocal refs
        e=x.get("evidence_ids",[]);f=x.get("finding_ids",[])
        need(set(e)<=known and set(f)<=set(fids),"unknown evidence or finding ref")
        refs+=len(e)+len(f)
    def within(iv):
        need(iv is not None and any(lo<=iv[0] and iv[1]<=hi for lo,hi in union),"audio observation outside declared coverage")
    for dim in z["dimensions"].values():
        if dim["status"] in ("NOT_ASSESSED","NOT_APPLICABLE"):
            need(not dim["findings"] and bool(dim["missing"]),"unassessed dimension must explain omission")
        elif dim["status"]=="OBSERVED":need(bool(dim["findings"]),"observed dimension empty")
    for f in findings:
        iv=span(f["interval_s"]);check_refs(f)
        if f["kind"]=="AUDIO_OBSERVATION":within(iv);need(bool(f["audio_cue"]),"audio cue absent")
        if f["kind"] in ("TECHNICAL_MEASUREMENT","TECHNICAL_CANDIDATE"):
            need(bool(f["evidence_ids"]),"technical finding unbound")
    for key in ("sections","lyrics"):
        for x in z[key]:within(span(x["interval_s"]))
    for x in z["adaptation"]:
        span(x["interval_s"]);check_refs(x)
    for x in z["candidate_relations"]:
        check_refs(x);need(bool(x["finding_ids"] or x["evidence_ids"]),"unbound relation")
    feedback_ids=[]
    for group in z["feedback"].values():
        if group["status"]=="CANDIDATE":need(bool(group["items"]) and group["reason"] is None,"empty feedback candidate")
        else:need(not group["items"] and bool(group["reason"] and group["reason"].strip()),"feedback abstention")
        for x in group["items"]:
            feedback_ids.append(x["id"]);span(x["interval_s"]);check_refs(x)
            # Unconfirmed requests may have no evidence; remain proposals, never claims.
    need(len(set(fids+sids+feedback_ids))==len(fids+sids+feedback_ids),"duplicate feedback id")
    for x in legacy_feedback:span(x["interval_s"]);check_refs(x)
    return dict(dimensions=len(z["dimensions"]),findings=len(findings),sections=len(sids),
       lyrics=len(z["lyrics"]),adaptation=len(z["adaptation"]),relations=len(z["candidate_relations"]),
       feedback_items=len(feedback_ids),legacy_feedback=len(legacy_feedback),references_checked=refs,
       intervals_checked=checked,declared_coverage_frames=union,audio_access="SELF_REPORTED_ONLY",
       independent_accuracy="NOT_ASSESSED",acceptedClaims=0,canonical_import=False)

def inspect(raw, *, task_id,source_sha,request_sha,clock,evidence_ids,expected_sha,max_bytes):
    """Inspect an original v2 response only. No authority or provider attestation."""
    z=_decode(raw,expected_sha,max_bytes)
    _validate(z,schema(task_id,source_sha,request_sha,clock))
    return _semantic(z,clock,evidence_ids)

def migrate_legacy(raw, legacy_schema, *,task_id,source_sha,manifest_sha,clock,
                   evidence_ids,expected_sha,expected_schema_sha,max_bytes):
    """Local envelope, never an original v2 provider return. Preserve raw SHA and
    original feedback; mark newly requested modules unassessed rather than fabricate.
    """
    z=_decode(raw,expected_sha,max_bytes)
    need(pin(expected_schema_sha) and sha(legacy_schema)==expected_schema_sha,"legacy schema pin")
    spec=load(legacy_schema);Draft202012Validator.check_schema(spec);_validate(z,spec)
    need(z["format"]==LEGACY and z["pilot_id"]==task_id and z["source_sha256"]==source_sha,"legacy identity")
    out=copy.deepcopy(z);old=out.pop("pipeline_feedback")
    out["format"]=FORMAT;out["request_sha256"]=manifest_sha
    out["feedback"]={k:dict(status="NOT_ASSESSED",items=[],reason="legacy return did not report this typed module") for k in MODULES}
    _validate(out,schema(task_id,source_sha,manifest_sha,clock))
    report=_semantic(out,clock,evidence_ids,old)
    return dict(format="audio-kg-r2-local-migration/1",origin="LOCAL_MIGRATED_NO_PROVIDER_ECHO",
      original_response_sha256=expected_sha,legacy_schema_sha256=expected_schema_sha,
      local_manifest_sha256=manifest_sha,normalized_candidate=out,unclassified_legacy_feedback=old,
      inspection=report,canonical_import=False)
