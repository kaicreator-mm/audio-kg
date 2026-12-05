"""Bounded single-stage qualification envelope; never a production intent.

Reuse source identity, existing duration profile and actual authority resolution.
No scheduler, lease, provider or process supervision in this contract.
"""
import hashlib
import json
import pipeline_v2_intent as p
import pipeline_v2_qualification as q
import sap_v2_contract as c

FORMAT = "audio-kg-bounded-qualification/1"
TASKS = {"prepare":"R01", "demucs":"R01Q", "mix_cpu":"R02A",
         "stem_cpu":"R02B", "semantic":"R03Q", "local_asr":"R03"}

def freeze(path, source, stage, recipe_sha, card_sha, authority_sha, budget,
           *, read_blob, admit, duration="standard-120"):
    """Admit exactly one actual source/stage and bounded experiment card.

    admit receives the pinned proposed envelope and current source authority.
    Stage owner enforces resource limits and current lease at actual execution.
    """
    c.need(stage in TASKS and callable(admit) and callable(read_blob), "trial authority")
    actual=p.source_identity(path,source["content_sha256"],source["source_ref"],source["group"])
    c.need(actual==source,"trial source drift")
    from shared_pipeline.contracts import duration_profile
    spec=duration_profile(duration)
    c.need(source["bytes"]<=spec["max_bytes"],"trial source byte limit")
    c.need(set(budget)=={"wall_seconds","host_bytes","gpu_bytes","output_bytes","provider_calls"}
           and all(type(x) is int and x>=0 for x in budget.values())
           and all(budget[k]>0 for k in ("wall_seconds","host_bytes","output_bytes"))
           and budget["provider_calls"]==(1 if stage=="semantic" else 0)
           and (stage!="semantic" or budget["gpu_bytes"]==0), "trial budget")
    pins={"recipe_sha256":recipe_sha,"card_sha256":card_sha,"authority_sha256":authority_sha}
    for sha in pins.values():
        raw=read_blob(sha)
        c.need(c.pin(sha) and isinstance(raw,bytes) and hashlib.sha256(raw).hexdigest()==sha,
               "trial evidence pin")
    card=q.pinned_object(read_blob(card_sha),card_sha)
    c.need(card.get("task")==TASKS[stage] and card.get("stage")==stage
           and card.get("recipe_sha256")==recipe_sha and card.get("budget")==budget
           and card.get("format")=="audio-kg-trial-card/1"
           and card.get("source_sha256")==source["content_sha256"],"trial card binding")
    c.need(isinstance(card.get("metrics"),list) and card["metrics"]
           and isinstance(card.get("decision_rule"),str) and card["decision_rule"].strip(),
           "trial metrics")
    out=dict(format=FORMAT,kind="QUALIFICATION_INTENT",source=actual,stage=stage,
             duration_profile=spec,budget=dict(budget),**pins)
    c.need(admit(c.canonical(out)) is True,"trial not admitted")
    return c.canonical(out)

def authorize(raw, expected_sha, path, *, read_blob, admit):
    """Revalidate current actual bytes, card, budget and authority before a trial.

    External anchor is supplied by owning stage/controller. This method does
    not enforce actual elapsed time/memory or spend provider calls.
    """
    obj=q.pinned_object(raw,expected_sha)
    c.need(obj.get("format")==FORMAT and obj.get("kind")=="QUALIFICATION_INTENT",
           "trial intent kind")
    again=freeze(path,obj["source"],obj["stage"],obj["recipe_sha256"],obj["card_sha256"],
                 obj["authority_sha256"],obj["budget"],read_blob=read_blob,admit=admit,
                 duration=obj["duration_profile"]["name"])
    c.need(again==raw,"trial intent drift")
    return json.loads(raw)
