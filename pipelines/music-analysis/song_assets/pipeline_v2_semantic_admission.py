"""P06 non-dispatch audio candidate admission over the frozen P01 intent.

P09 owns atomic budget reservation and actual invocation; a preflight receipt
does not authorize a transfer or count a provider call.
"""
import sap_v2_contract as c
import r03q_combined as combined
import pipeline_v2_intent as intent

ROUTE="GEMINI_DRIVE_AUDIO_MANUAL"
def preflight(intent_bytes,expected_intent_sha,snapshot,request,expected_request_sha,
              permission,*,verify_objects,authorize_current,qualify_recipe):
    plan=intent.load_intent(intent_bytes)
    c.need(combined.sha(intent_bytes)==expected_intent_sha,"P06 audio intent anchor")
    c.need("semantic" in plan["stages"] and "external_processing" in plan["rights"],
           "P06 audio intent not selected")
    s=c.load_snapshot(snapshot);q=combined.load(request)
    c.need(combined.sha(request)==expected_request_sha and c.canonical(q)==request and
           q["format"]=="audio-kg-sap-request/2" and q["route"]==ROUTE and
           q["components"]==list(combined.COMPONENTS),"P06 audio request identity")
    c.need(s["intent_sha256"]==expected_intent_sha and s["source_sha256"]==plan["source"]["content_sha256"]
           and q["snapshot_sha256"]==combined.sha(snapshot),"P06 audio source/snapshot")
    c.need(isinstance(permission,bytes) and bool(permission) and
           combined.sha(permission)==q["permission_sha256"]==plan["rights"]["external_processing"],
           "P06 audio permission binding")
    limits=q["limits"];budget=plan["budgets"]
    c.need(set(limits)=={"audio_bytes","audio_frames","response_bytes","calls","timeout_seconds"} and
           all(type(v) is int and v>0 for v in limits.values()) and limits["calls"]==1 and
           budget["provider_calls"]>=1 and limits["timeout_seconds"]<=min(600,budget["provider_timeout_seconds"]) and
           limits["response_bytes"]<=65536 and s["audio"]["bytes"]<=limits["audio_bytes"]<=budget["storage_bytes"] and
           s["audio"]["end_frame"]-s["audio"]["start_frame"]<=limits["audio_frames"]<=360*s["clock"]["sample_rate_hz"],
           "P06 audio budget")
    c.need(qualify_recipe("semantic",plan["recipes"]["semantic"],plan["decisions"]["semantic"]) is True,
           "P06 audio recipe qualification")
    # Owning caller must reverify actual source, P02 mapping/audio/brief/prompt/schema and evidence pins.
    c.need(verify_objects(snapshot,request) is True,"P06 audio actual objects")
    out=c.canonical(dict(format="audio-kg-p06-audio-preflight/1",source_sha256=s["source_sha256"],
         intent_sha256=expected_intent_sha,request_sha256=expected_request_sha,
         snapshot_sha256=combined.sha(snapshot),permission_sha256=q["permission_sha256"],route=ROUTE,
         recipe_sha256=plan["recipes"]["semantic"],decision_sha256=plan["decisions"]["semantic"],
         limits=limits,status="PREFLIGHT_ONLY_NOT_DISPATCH",reservation="REQUIRED_FROM_P09",
         provider_calls_executed=0,acceptedClaims=0))
    c.need(authorize_current(out) is True,"P06 audio current authority")
    return out
