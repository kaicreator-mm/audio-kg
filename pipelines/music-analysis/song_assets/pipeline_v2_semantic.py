"""P06 local request/import adapter. Fixture-only; no provider dispatch or truth grant."""
import pipeline_v2_intent as intent
import pipeline_v2_encoded_audio as encoded
import pipeline_v2_prepare as prep
import r03q_combined as combined
import r03q_component_import as components
import sap_v2_contract as contract

ROUTE = "FIXTURE_ONLY_NO_DISPATCH"
ROLE_MAP = {"lyrics":"lyrics", "sections":"sections", "arrangement":"activity",
            "expression":"expression", "song_knowledge":"song_knowledge",
            "adaptation":"adaptation"}

def prepare_request(path, intent_bytes, expected_intent_sha, prepared, samples,
                    expected_prepared_sha, start, end, prompt, schema, permission,
                    limits, *, authorize_local, authorize_fixture):
    """Bind actual P02 source/recipe/encoded bytes and a deterministic preseal brief.
    The fixture permission resolver is separate from local source authorization.
    No callable provider transport and no externally authorized route in this slice.
    """
    plan = intent.load_intent(intent_bytes)
    contract.need(combined.sha(intent_bytes)==expected_intent_sha, "P06 intent anchor")
    source = plan["source"]
    actual = intent.source_identity(path,source["content_sha256"],source["source_ref"],source["group"])
    contract.need(actual==source and authorize_local(actual) is True,"P06 current source authority")
    contract.need(isinstance(permission,bytes) and bool(permission),"P06 fixture permission bytes")
    obj = prep.verify_pcm(prepared,samples,expected_prepared_sha,source)
    verify = lambda i,s,h: (i,s,h)==(expected_intent_sha,source,expected_prepared_sha)
    audio,mapping,snapshot = encoded.make(prepared,samples,expected_prepared_sha,source,
                    expected_intent_sha,start,end,authorize_local=authorize_local,
                    verify_intent=verify,max_bytes=limits["audio_bytes"])
    snap = contract.load_snapshot(snapshot)
    brief = contract.canonical(dict(format="audio-kg-p06-preseal-brief/1",
                source_sha256=source["content_sha256"],snapshot_sha256=combined.sha(snapshot),
                clock=snap["clock"],audio=snap["audio"],evidence=snap["evidence"],
                unavailable=snap["unavailable"],acceptedClaims=0))
    blobs = {combined.sha(b):b for b in (intent_bytes,prepared,audio,mapping,permission,
                contract.canonical(obj["native"]),contract.canonical(obj["quality"]),
                contract.canonical(obj["native"]["recipe"]),brief,prompt,schema)}
    request = combined.prepare(snapshot,brief,prompt,schema,ROUTE,combined.sha(permission),limits,
                resolve_blob=blobs.get,permission_resolver=authorize_fixture)
    return dict(snapshot=snapshot,brief=brief,audio=audio,mapping=mapping,request=request,
                permission=permission,prompt=prompt,schema=schema)

def role_states(report):
    """Map evidence candidates to SAP roles; never fabricate canonical event assets."""
    states=combined.load(report)["states"]
    def row(items):
        if any(x["reason"]=="CANDIDATE_ONLY" for x in items):
            status,reason="PARTIAL","semantic candidate evidence only"
        elif any(x["status"]=="FAILED" for x in items):
            status,reason="FAILED","semantic child rejected"
        elif any(x["status"]=="PARTIAL" for x in items):
            status,reason="PARTIAL","semantic abstention"
        else:
            status,reason="NOT_RUN","semantic child missing"
        return dict(status=status,reason=reason,artifact_id=None,witness_sha256=None)
    result={v:row([states[k]]) for k,v in ROLE_MAP.items()}
    result["review"]=row([states["review:"+k] for k in combined.DIMENSIONS])
    return result

def import_return(bundle, raw, *, expected_request_sha, expected_response_sha,
                  authorize_import, authorize_fixture):
    """Recheck request-bound byte pins and current fixture/import authority."""
    q=combined.load(bundle["request"]);s=contract.load_snapshot(bundle["snapshot"])
    contract.need(q["route"]==ROUTE and q["snapshot_sha256"]==combined.sha(bundle["snapshot"]),
                  "P06 fixture route")
    for key in ("brief","prompt","schema","permission"):
        contract.need(combined.sha(bundle[key])==q[key+"_sha256"],"P06 request object drift")
    contract.need(combined.sha(bundle["audio"])==s["audio"]["sha256"] and
                  len(bundle["audio"])==s["audio"]["bytes"] and
                  combined.sha(bundle["mapping"])==s["audio"]["mapping_sha256"],"P06 audio mapping drift")
    contract.need(authorize_fixture(s["source_sha256"],"external_processing",
                    q["permission_sha256"],s["audio"],ROUTE) is True,"P06 current fixture authority")
    report,children=components.inspect(bundle["snapshot"],bundle["request"],raw,bundle["schema"],
                  expected_request_sha=expected_request_sha,expected_response_sha=expected_response_sha,
                  authorize_import=authorize_import)
    return report,children,role_states(report)

def readback(bundle, raw, report, children, roles, **kwargs):
    actual=import_return(bundle,raw,**kwargs)
    contract.need(actual==(report,children,roles),"P06 candidate readback drift")
    return combined.load(report)
