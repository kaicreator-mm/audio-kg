"""P06 manual-audio route: construct and revalidate a local request, never upload.

Actual provider execution, reservation and response attestation are separate.
Use the existing P02 encoded mapping and R03Q limited candidate interface.
"""
import pipeline_v2_intent as intent
import pipeline_v2_prepare as prep
import pipeline_v2_encoded_audio as encoded
import pipeline_v2_semantic as sem
import pipeline_v2_semantic_admission as admission
import r03q_combined as combined
import r03q_component_import as components
import sap_v2_contract as c

DOC="docs/architecture/v020/sap-v2/"
PROMPT=DOC+"R03Q-COMBINED-AUDIO-PROMPT.md"
SCHEMA=DOC+"R03Q-COMBINED-RESPONSE.schema.json"
ROUTE=admission.ROUTE

def _make(path, intent_bytes, expected_intent_sha, prepared, samples,
          expected_prepared_sha, start, end, permission, limits, *,
          registry_args, authorize_local, authorize_scope, qualify_recipe):
    plan=intent.load_intent(intent_bytes)
    c.need(combined.sha(intent_bytes)==expected_intent_sha,"manual intent anchor")
    c.need("semantic" in plan["stages"] and "external_processing" in plan["rights"],
           "manual semantic not selected")
    c.need(isinstance(permission,bytes) and bool(permission) and
           combined.sha(permission)==plan["rights"]["external_processing"],"manual permission pin")
    c.need(qualify_recipe("semantic",plan["recipes"]["semantic"],plan["decisions"]["semantic"]) is True,
           "manual recipe qualification")
    budget=plan["budgets"]
    c.need(set(limits)=={"audio_bytes","audio_frames","response_bytes","calls","timeout_seconds"} and
           all(type(v) is int and v>0 for v in limits.values()) and limits["calls"]==1 and
           budget["provider_calls"]>=1 and limits["audio_bytes"]<=budget["storage_bytes"] and
           limits["timeout_seconds"]<=min(600,budget["provider_timeout_seconds"]) and
           limits["response_bytes"]<=65536,"manual limits")
    source=plan["source"]
    actual=intent.source_identity(path,source["content_sha256"],source["source_ref"],source["group"])
    c.need(actual==source and authorize_local(actual) is True,"manual current source authority")
    obj=prep.verify_pcm(prepared,samples,expected_prepared_sha,source)
    binding=sem.bind_r03q(**registry_args)
    # Resolve exactly the registered prompt and schema, not user/provider substitutions.
    registered={a["path"]:a["blob"] for m in combined.load(binding)["modules"] for a in m["assets"]}
    import hashlib
    def registered_bytes(path):
        raw=registry_args["read_asset"](path)
        c.need(isinstance(raw,bytes) and hashlib.sha1(("blob "+str(len(raw))+chr(0)).encode()+raw).hexdigest()==registered[path],
               "manual registered request asset")
        return raw
    prompt,schema=map(registered_bytes,(PROMPT,SCHEMA))
    audio,mapping,snapshot=encoded.make(prepared,samples,expected_prepared_sha,source,expected_intent_sha,
        start,end,authorize_local=authorize_local,
        verify_intent=lambda i,s,h:(i,s,h)==(expected_intent_sha,source,expected_prepared_sha),
        max_bytes=limits["audio_bytes"])
    s=c.load_snapshot(snapshot)
    # P02 evidence is whole-source deterministic material, not excerpt measurements.
    # The typed scope explicitly grants the exact brief (including these values).
    evidence={"source-clock":obj["native"],"decoded-quality":obj["quality"]}
    c.need(set(evidence)==set(s["evidence"]) and all(combined.sha(c.canonical(v))==s["evidence"][k]["sha256"] for k,v in evidence.items()),
           "manual supplied evidence bytes")
    brief=c.canonical(dict(format="audio-kg-p06-manual-brief/1",source_sha256=s["source_sha256"],
        snapshot_sha256=combined.sha(snapshot),clock=s["clock"],audio=s["audio"],
        evidence_scope="WHOLE_DECODED_SOURCE_NOT_EXCERPT",evidence=evidence,
        evidence_pins=s["evidence"],unavailable=s["unavailable"],
        module_binding_sha256=combined.sha(binding),acceptedClaims=0))
    c.need(len(brief)<=65536,"manual brief bound")
    grant=c.canonical(dict(format="audio-kg-p06-manual-scope/1",source_sha256=s["source_sha256"],
        intent_sha256=expected_intent_sha,usage="external_processing",route=ROUTE,
        permission_sha256=combined.sha(permission),audio=s["audio"],brief_sha256=combined.sha(brief),
        prompt_sha256=combined.sha(prompt),schema_sha256=combined.sha(schema),limits=limits,
        evidence_sha256={k:v["sha256"] for k,v in s["evidence"].items()},acceptedClaims=0))
    blobs={combined.sha(b):b for b in (intent_bytes,prepared,audio,mapping,permission,
        c.canonical(obj["native"]),c.canonical(obj["quality"]),c.canonical(obj["native"]["recipe"]),
        brief,prompt,schema)}
    def scope(source_sha,usage,pin,audio_desc,route):
        return (source_sha,usage,pin,audio_desc,route)==(s["source_sha256"],"external_processing",
            combined.sha(permission),s["audio"],ROUTE) and authorize_scope(permission,grant) is True
    request=combined.prepare(snapshot,brief,prompt,schema,ROUTE,combined.sha(permission),limits,
        resolve_blob=blobs.get,permission_resolver=scope)
    # The concrete bytes were reconstructed above, not accepted by a generic true callback.
    receipt=admission.preflight(intent_bytes,expected_intent_sha,snapshot,request,combined.sha(request),permission,
        verify_objects=lambda ss,qq:(ss,qq)==(snapshot,request),
        authorize_current=lambda _:authorize_scope(permission,grant) is True,
        qualify_recipe=qualify_recipe)
    return dict(snapshot=snapshot,brief=brief,audio=audio,mapping=mapping,request=request,
        permission=permission,prompt=prompt,schema=schema,binding=binding,scope=grant,preflight=receipt)

def prepare_request(*args,**kwargs):
    """Local immutable request construction; no dispatch or reservation."""
    return _make(*args,**kwargs)

def verify_request(bundle,expected_request_sha,*args,**kwargs):
    """Reconstruct actual P02 bytes and current authorization; reject any drift."""
    c.need(c.pin(expected_request_sha) and combined.sha(bundle["request"])==expected_request_sha,
           "manual external request anchor")
    expected=_make(*args,**kwargs)
    c.need(bundle==expected,"manual request bundle drift")
    return combined.load(expected["preflight"])

def import_return(bundle,raw,expected_request_sha,expected_response_sha,*args,authorize_import,**kwargs):
    """Independent children of a returned file; declared audio is not attested."""
    verify_request(bundle,expected_request_sha,*args,**kwargs)
    report,children=components.inspect(bundle["snapshot"],bundle["request"],raw,bundle["schema"],
        expected_request_sha=expected_request_sha,expected_response_sha=expected_response_sha,
        authorize_import=authorize_import)
    return report,children,sem.role_states(report)

def evidence_payloads(bundle,raw,expected_request_sha,expected_response_sha,*args,authorize_import,**kwargs):
    """Existing SAP evidence-only projection; owning S03/S04 stage the bytes.
    Exclude private permission and encoded audio from this candidate projection.
    """
    report,children,roles=import_return(bundle,raw,expected_request_sha,expected_response_sha,*args,
        authorize_import=authorize_import,**kwargs)
    data=sem._payloads(bundle,raw,report,children)
    data.update({"p06-preflight":bundle["preflight"],"p06-scope":bundle["scope"]})
    return data,roles


def stage_candidates(root,bundle,raw,expected_request_sha,expected_response_sha,*args,
                     provenance_id,authorize_import,**kwargs):
    """Stage independently validated manual-route candidates, without publication."""
    data,roles=evidence_payloads(bundle,raw,expected_request_sha,expected_response_sha,*args,
        authorize_import=authorize_import,**kwargs)
    return sem._stage_payloads(root,data,provenance_id),roles

def read_indexed_candidates(root,bundle,raw,expected_request_sha,expected_response_sha,*args,
                            authorize_import,**kwargs):
    """Revalidate current scope, actual request bytes and actual indexed evidence."""
    data,roles=evidence_payloads(bundle,raw,expected_request_sha,expected_response_sha,*args,
        authorize_import=authorize_import,**kwargs)
    sem._read_indexed_payloads(root,bundle["snapshot"],data)
    return data["p06-report"],roles
