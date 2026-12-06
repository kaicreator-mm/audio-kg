"""R03Q/P06 bounded component import: no dispatch, publication or knowledge grant.

Envelope identity is atomic; independently checked children can remain useful
when a sibling is missing or malformed. Keep exact original response bytes.
Use existing S02 evidence and existing SAP review dimension keys.
"""
import json
from jsonschema import Draft202012Validator,ValidationError
import sap_v2_contract as c
import r03q_combined as r

GROUPS={"components":r.ROLES,"dimensions":r.DIMENSIONS}
IDENTITY={"format","source_sha256","request_sha256","audio_access","acceptedClaims"}
TOP=IDENTITY|{"components","dimensions","adaptation"}

def inspect(snapshot,request,raw,schema,*,expected_request_sha,expected_response_sha,authorize_import):
    c.need(c.pin(expected_request_sha) and c.pin(expected_response_sha) and
           r.sha(request)==expected_request_sha and r.sha(raw)==expected_response_sha,"component import pins")
    s=c.load_snapshot(snapshot);q=r.load(request)
    c.need(c.canonical(q)==request and q["format"]=="audio-kg-sap-request/2"
           and q["snapshot_sha256"]==r.sha(snapshot) and q["schema_sha256"]==r.sha(schema)
           and q["components"]==list(r.COMPONENTS) and q["limits"]["calls"]==1,"component import request")
    c.need(0<len(raw)<=min(q["limits"]["response_bytes"],65536),"component import size")
    z=r.load(raw);contract=r.load(schema)
    c.need(IDENTITY<=set(z)<=TOP,"component envelope fields")
    for key in IDENTITY:Draft202012Validator(contract["properties"][key]).validate(z[key])
    c.need(type(z["acceptedClaims"]) is int and z["acceptedClaims"]==0 and
           z["request_sha256"]==expected_request_sha and z["source_sha256"]==s["source_sha256"],"component import identity")
    c.need(callable(authorize_import) and authorize_import(s["source_sha256"],expected_request_sha,expected_response_sha) is True,
           "component import authority")
    duration=(s["audio"]["end_frame"]-s["audio"]["start_frame"])/s["clock"]["sample_rate_hz"]
    outputs={};states={};unknown={}
    def validate_child(name,obj,rule,item_key):
        validator=Draft202012Validator(dict(rule,**{"$defs":contract["$defs"]}))
        try:
            validator.validate(obj)
            items=obj[item_key]
            c.need((obj["status"]=="CANDIDATE" and bool(items) and obj["reason"] is None) or
                   (obj["status"]=="ABSTAIN" and not items and bool(obj["reason"] and obj["reason"].strip())),"candidate/abstention")
            if item_key=="plans":c.need(obj["status"]=="ABSTAIN" or 2<=len(items)<=4,"creative directions count")
            for item in items:
                for ref in item["evidence"]:
                    if ref["kind"]=="SUPPLIED":c.need(ref["evidence_id"] in s["evidence"],"unsupplied evidence")
                    else:c.need(z["audio_access"]=="DECLARED" and 0<=ref["start_seconds"]<ref["end_seconds"]<=duration,
                                "audio declared interval")
        except (ValidationError,ValueError):
            # Avoid copying malformed private response content into a diagnostic.
            states[name]=dict(status="FAILED",reason="CHILD_SCHEMA_OR_EVIDENCE_REJECTED",returned=0,artifact_sha256=None)
            return
        if obj["status"]=="ABSTAIN":
            states[name]=dict(status="PARTIAL",reason="DECLARED_ABSTENTION",returned=0,artifact_sha256=None)
            return
        # Evidence-only candidate: no invented canonical SAP event/role truth.
        data=c.canonical(dict(format="audio-kg-r03q-component-candidate/1",role=name,source_sha256=s["source_sha256"],
             request_sha256=expected_request_sha,response_sha256=expected_response_sha,raw_child=obj,
             audio_access="DECLARED_NOT_INDEPENDENTLY_ATTESTED" if z["audio_access"]=="DECLARED" else z["audio_access"],
             native_excerpt=[s["audio"]["start_frame"],s["audio"]["end_frame"]],status="PARTIAL",acceptedClaims=0))
        outputs[name]=data
        states[name]=dict(status="PARTIAL",reason="CANDIDATE_ONLY",returned=len(items),artifact_sha256=r.sha(data))
    for group,keys in GROUPS.items():
        obj=z.get(group);name=lambda k:k if group=="components" else "review:"+k
        if not isinstance(obj,dict):
            for k in keys:states[name(k)]=dict(status="NOT_RUN" if group not in z else "FAILED",reason="GROUP_MISSING_OR_MALFORMED",returned=0,artifact_sha256=None)
            continue
        unknown[group]=len(set(obj)-set(keys))
        for k in keys:
            if k not in obj:states[name(k)]=dict(status="NOT_RUN",reason="CHILD_MISSING",returned=0,artifact_sha256=None)
            else:validate_child(name(k),obj[k],contract["properties"][group]["properties"][k],"items")
    if "adaptation" in z:validate_child("adaptation",z["adaptation"],contract["properties"]["adaptation"],"plans")
    else:states["adaptation"]=dict(status="NOT_RUN",reason="CHILD_MISSING",returned=0,artifact_sha256=None)
    return c.canonical(dict(format="audio-kg-r03q-component-import/1",source_sha256=s["source_sha256"],
        request_sha256=expected_request_sha,response_sha256=expected_response_sha,snapshot_sha256=r.sha(snapshot),
        status="PARTIAL",states=states,unrecognized_child_counts=unknown,quality="NOT_ASSESSED",
        lyric_accuracy="NOT_ASSESSED",provider_attestation="UNRESOLVED",acceptedClaims=0)),outputs

def readback(snapshot,request,raw,schema,report,outputs,*,expected_request_sha,expected_response_sha,authorize_import):
    expected,children=inspect(snapshot,request,raw,schema,expected_request_sha=expected_request_sha,
                              expected_response_sha=expected_response_sha,authorize_import=authorize_import)
    c.need(report==expected and outputs==children,"component import readback drift")
    return json.loads(report)
