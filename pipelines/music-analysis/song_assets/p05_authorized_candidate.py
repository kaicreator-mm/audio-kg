"""Source-authorized P05 candidate integration, no publication or dispatch.

The owning caller must resolve current delivery, region and recipe authority.
Reuses the existing native PCM reader; never substitutes reference fixtures
for retained source audio. Candidate binding does not grant rights.
"""
import hashlib
import sap_v2_contract as c
import scoped_delivery as delivery
from pipeline_v2_qualification import pinned_object
from pipeline_v2_stem_assets import read_region, ROLES
from pipeline_v2_stem_features import REQUIRED
from song_assets import p05_feature_payload as payload, p05_sap_projection as projection
from music_algorithms import local_voicing

CANDIDATES={
    "CAP-P05-FEATURE-PAYLOAD@1":"IMPL-P05-FEATURE-PAYLOAD@1",
    "CAP-P05-SAP-PROJECTION@1":"IMPL-P05-SAP-PROJECTION@1",
}
NEGATIVE="69e87325df369984448ca0bbc3548f1365ce8b9d04764cd356bb0ce45df7118d"

def digest(raw):return hashlib.sha256(raw).hexdigest()

def _binding(raw,pin,expected):
    z=pinned_object(raw,pin)
    c.need(z["format"]=="audio-kg-scoped-module-binding/1" and z["scope"]=="ADAPTATION_EVALUATION_ONLY"
           and z["acceptedClaims"]==0 and len(z["modules"])==len(expected)
           and {m["capability"]:m["implementation"] for m in z["modules"]}==expected,
           "P05 exact module binding")
    return z

def recipe(*,source,clock,interval,delivery_sha,handoff_sha,legacy_sha,candidate_sha,negative_sha,schema_sha,voicing_policy):
    c.clock_check(clock)
    a,b=interval;c.bounds(a,b,clock)
    R=clock["sample_rate_hz"]
    c.need(b is not None and 1<=(b-a)//R<=8 and (b-a)%R==0,"P05 complete seconds")
    c.need(all(c.pin(v) for v in (source,delivery_sha,handoff_sha,legacy_sha,candidate_sha,negative_sha,schema_sha))
           and negative_sha==NEGATIVE and voicing_policy in (None,local_voicing.POLICY),"P05 recipe pins")
    return c.canonical(dict(format="audio-kg-p05-candidate-recipe/1",scope="ADAPTATION_EVALUATION_ONLY",
        source_sha256=source,clock=clock,interval=interval,delivery_sha256=delivery_sha,handoff_sha256=handoff_sha,
        legacy_binding_sha256=legacy_sha,candidate_binding_sha256=candidate_sha,negative_evidence_sha256=negative_sha,
        record_schema_sha256=schema_sha,voicing_policy=voicing_policy,minimum_rms=1/32768,
        source_mapping="NATIVE_GEOMETRY_ONLY",acceptedClaims=0))

def analyze(root,bundle,anchor,handoff,handoff_sha,legacy,legacy_sha,candidate,candidate_sha,negative,negative_sha,
            schema_raw,schema_sha,start,end,*,voicing_policy=None,authorize,authorize_region,authorize_recipe,authorize_payload):
    import json
    blobs=delivery.verify(bundle,anchor,authorize=authorize)
    r=json.loads(blobs["receipt"]);h=pinned_object(handoff,handoff_sha)
    c.need(r["stage"]=="demucs" and h["format"]=="audio-kg-p03-consumer-handoff/1"
           and h["delivery_sha256"]==anchor and h["source_sha256"]==r["source_sha256"]
           and h["clock"]==r["clock"] and h["status"]=="PARTIAL" and h["acceptedClaims"]==0
           and h["production_eligible"] is False,"P05 P03 handoff")
    _binding(legacy,legacy_sha,REQUIRED);_binding(candidate,candidate_sha,CANDIDATES)
    c.need(digest(negative)==negative_sha==NEGATIVE,"P05 negative evidence")
    schema=pinned_object(schema_raw,schema_sha)
    clock=r["clock"];source=r["source_sha256"]
    rec=recipe(source=source,clock=clock,interval=[start,end],delivery_sha=anchor,handoff_sha=handoff_sha,
        legacy_sha=legacy_sha,candidate_sha=candidate_sha,negative_sha=negative_sha,schema_sha=schema_sha,voicing_policy=voicing_policy)
    c.need(callable(authorize_recipe) and authorize_recipe(rec) is True,"P05 candidate recipe authority")
    manifest=blobs["stem_manifest"];mh=digest(manifest);tracks={};reads={}
    for role in ROLES:
        tracks[role],reads[role]=read_region(manifest,mh,root,role,start,end,authorize=authorize_region)
    raw,arrays=payload.build(tracks,clock["sample_rate_hz"],start,end,minimum_rms=1/32768,voicing_policy=voicing_policy)
    ph=digest(raw);rh=digest(rec)
    projected,events=projection.project(raw,arrays,payload_sha=ph,source_sha=source,clock=clock,
        provenance_id="p05-candidate",record_schema=schema,authorize=lambda s,p,t,v:
        callable(authorize_payload) and authorize_payload(rh,s,p,t,v) is True)
    result=c.canonical(dict(format="audio-kg-p05-candidate-adaptation/1",source_sha256=source,clock=clock,interval=[start,end],
        recipe_sha256=rh,delivery_sha256=anchor,handoff_sha256=handoff_sha,stem_manifest_sha256=mh,
        reads=reads,payload_sha256=ph,artifacts={k:dict(sha256=digest(v),bytes=len(v),status="PARTIAL") for k,v in projected.items()},
        counts={k:len(v) for k,v in events.items()},status="PARTIAL",reference_quality="NOT_ASSESSED",
        singer_asset="NOT_QUALIFIED",production_eligible=False,acceptedClaims=0))
    return result,rec,projected
