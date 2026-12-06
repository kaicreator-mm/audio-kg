"""R03Q combined preseal interface; no dispatch, upload or truth promotion."""
import hashlib,json,math
from jsonschema import Draft202012Validator
import sap_v2_contract as c
DIMENSIONS=("composition","harmony","rhythm","lyrics","lyric_melody","vocal","arrangement","structure","production","style","overall")
ROLES=("lyrics","sections","arrangement","expression","song_knowledge")
COMPONENTS=("lyrics","structure","arrangement","expression","semantic")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def load(raw):
    def unique(pairs):
        d={}
        for k,v in pairs:
            c.need(k not in d,"duplicate response key");d[k]=v
        return d
    def bad(_):raise ValueError("nonfinite JSON")
    def finite(x):
        v=float(x);c.need(math.isfinite(v),"nonfinite JSON");return v
    obj=json.loads(raw,object_pairs_hook=unique,parse_constant=bad,parse_float=finite)
    c.need(isinstance(obj,dict),"response object");return obj
def prepare(snapshot,brief,prompt,schema,route,permission_sha,limits,*,resolve_blob,permission_resolver):
    """No dispatch. Actual snapshot audio/evidence/brief/prompt/schema bytes must resolve."""
    s=c.load_snapshot(snapshot)
    c.need(limits["calls"]==1 and limits["response_bytes"]<=65536 and limits["timeout_seconds"]<=600
           and limits["audio_frames"]<=360*s["clock"]["sample_rate_hz"],"one bounded combined request")
    for pin in [s["audio"]["sha256"],s["audio"]["mapping_sha256"],s["intent_sha256"],s["recipe_sha256"],
                *[v[k] for v in s["evidence"].values() for k in ("sha256","provenance_sha256")]]:
        raw=resolve_blob(pin);c.need(isinstance(raw,bytes) and sha(raw)==pin,"snapshot object pin")
        if pin==s["audio"]["sha256"]:c.need(len(raw)==s["audio"]["bytes"],"audio bytes drift")
    Draft202012Validator.check_schema(load(schema))
    return c.request(snapshot,sha(brief),route,sha(prompt),sha(schema),list(COMPONENTS),limits,permission_sha,permission_resolver)
def inspect_response(snapshot,request,raw,schema,*,expected_request_sha,expected_response_sha):
    c.need(sha(request)==expected_request_sha and sha(raw)==expected_response_sha,"combined response pins")
    s=c.load_snapshot(snapshot);q=load(request)
    c.need(c.canonical(q)==request and q["format"]=="audio-kg-sap-request/2" and q["snapshot_sha256"]==sha(snapshot)
           and q["schema_sha256"]==sha(schema) and q["components"]==list(COMPONENTS) and q["limits"]["calls"]==1,
           "combined request identity")
    c.need(0<len(raw)<=min(q["limits"]["response_bytes"],65536),"combined response size")
    z=load(raw);Draft202012Validator(load(schema)).validate(z)
    c.need(z["request_sha256"]==expected_request_sha and z["source_sha256"]==s["source_sha256"] and z["acceptedClaims"]==0,"combined source/request")
    duration=(s["audio"]["end_frame"]-s["audio"]["start_frame"])/s["clock"]["sample_rate_hz"]
    def refs(items):
        for item in items:
            for ref in item["evidence"]:
                if ref["kind"]=="SUPPLIED":c.need(ref["evidence_id"] in s["evidence"],"unsupplied evidence")
                else:
                    c.need(z["audio_access"]=="DECLARED" and 0<=ref["start_seconds"]<ref["end_seconds"]<=duration,"audio declared interval")
    def check(section,items):
        c.need((section["status"]=="CANDIDATE" and bool(items) and section["reason"] is None) or
               (section["status"]=="ABSTAIN" and not items and bool(section["reason"] and section["reason"].strip())),"candidate/abstention")
        refs(items)
    coverage={}
    for name,section in list(z["components"].items())+[(("review:"+k),v) for k,v in z["dimensions"].items()]:
        check(section,section["items"]);coverage[name]=dict(status=section["status"],returned=len(section["items"]),independently_verified=0)
    a=z["adaptation"];check(a,a["plans"]);c.need(a["status"]=="ABSTAIN" or 2<=len(a["plans"])<=4,"creative directions count")
    coverage["adaptation"]=dict(status=a["status"],returned=len(a["plans"]),independently_verified=0)
    return dict(format="audio-kg-r03q-combined-response-inspection/1",source_sha256=s["source_sha256"],request_sha256=expected_request_sha,
                response_sha256=expected_response_sha,audio_access="DECLARED_NOT_INDEPENDENTLY_ATTESTED" if z["audio_access"]=="DECLARED" else z["audio_access"],
                coverage=coverage,quality="NOT_ASSESSED",lyric_accuracy="NOT_ASSESSED",provider_attestation="UNRESOLVED",acceptedClaims=0)
