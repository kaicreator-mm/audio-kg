"""P01 adapter over existing unified stage storage, not a second ledger.

The caller owns the admitted execution environment and externally pinned intent.
The original ledger integrity contract detects inconsistent local writes, not
coordinated malicious rewrites. The external receipt authority remains required.
"""
import hashlib
import sap_v2_contract as c
import pipeline_v2_intent as intent


def stage_name(stage):
    c.need(stage in intent.CORE, "unknown stage")
    return "sap_v2:" + stage


def stage_inputs(data, stage, previous, expected_intent_sha):
    plan = intent.load_intent(data)
    c.need(c.pin(expected_intent_sha) and hashlib.sha256(data).hexdigest() == expected_intent_sha,
           "intent anchor")
    c.need(stage in plan["stages"], "unselected stage")
    deps = plan["stages"][stage]
    c.need(set(previous) == set(deps), "stage prerequisite scope")
    for key, row in previous.items():
        c.need(row["intent_sha256"] == expected_intent_sha and row["stage"] == key
               and row["recipe_sha256"] == plan["recipes"][key]
               and row["status"] == "DONE" and c.pin(row["receipt_sha256"]),
               "stage prerequisite identity")
    return {"format":"audio-kg-v2-stage-input/1",
            "intent_sha256":expected_intent_sha,
            "source_sha256":plan["source"]["content_sha256"],
            "recipe_sha256":plan["recipes"][stage],
            "decision_sha256":plan["decisions"][stage],
            "prerequisites":{k:previous[k]["receipt_sha256"] for k in sorted(deps)}}


def read_receipt(db, data, stage, previous, expected_intent_sha, *, validate):
    """Read original ledger binding and payload; no writes and no caller-supplied payload."""
    import unified
    from knowledge_consumption import integrity
    inputs = stage_inputs(data, stage, previous, expected_intent_sha)
    name = stage_name(stage)
    key = unified.identity(name, inputs)
    payload, actual = integrity.read(db, inputs["source_sha256"], name, key, unified.identity)
    c.need(actual == inputs, "stage input drift")
    integrity.check_history(db, inputs["source_sha256"], name, key, payload, unified.identity)
    c.need(callable(validate) and validate(payload) is True, "stage output fitness")
    body = {"format":"audio-kg-v2-stage-receipt/1", "stage_identity":key,
            "inputs":inputs, "payload_sha256":integrity.digest(payload)}
    row = {"intent_sha256":expected_intent_sha,"stage":stage,
           "recipe_sha256":inputs["recipe_sha256"],"status":"DONE",
           "receipt_sha256":intent.digest(body)}
    return row, payload


def execute(db, data, stage, prior, expected_intent_sha, *, verify_prior, authorize, run, validate):
    """Only execute an eligible local stage through the existing ledger seam.

    The current external authority must explicitly admit this stage/intent.
    This function does not provide GPU leasing or provider budget enforcement.
    Those remain in the owning stage implementation.
    """
    import unified
    plan = intent.load_intent(data)
    c.need(stage != "semantic", "provider stage requires P06 authority")
    c.need(stage in intent.ready(data, prior, verify_prior,
                                 expected_intent_sha=expected_intent_sha), "stage not ready")
    c.need(callable(authorize) and authorize(plan, stage, expected_intent_sha) is True,
           "stage execution authority")
    inputs = stage_inputs(data, stage, {k:prior[k] for k in plan["stages"][stage]},
                          expected_intent_sha)
    c.need(callable(run) and callable(validate), "stage callable")
    def check(payload):
        c.need(validate(payload) is True, "stage output fitness")
    unified.stage(db, plan["source"]["source_ref"], inputs["source_sha256"],
                  stage_name(stage), inputs, run, validator=check)
    return read_receipt(db, data, stage, {k:prior[k] for k in plan["stages"][stage]},
                        expected_intent_sha, validate=validate)


def verified_local_receipts(db, data, receipts, expected_intent_sha, *,
                            validators, external_authority):
    """Resolve actual local DONE rows using the existing ledger, not status equality.

    External authority authenticates terminal/provider rows (including failure
    evidence) and the locally derived receipt for the current admitted scope.
    The ledger alone does not authorize a run or protect coordinated rewriting.
    """
    plan = intent.load_intent(data)
    c.need(set(receipts)<=set(plan["stages"]), "unexpected receipt")
    import json
    frozen = json.loads(c.canonical(receipts))
    def resolve(stage, checked):
        if stage in checked:
            return checked[stage]
        row = frozen[stage]
        if row["status"]=="DONE" and stage!="semantic":
            deps=plan["stages"][stage]
            c.need(all(k in frozen and resolve(k, checked) and frozen[k]["status"]=="DONE"
                       for k in deps), "unverified prerequisite")
            c.need(stage in validators, "missing output validator")
            actual,_=read_receipt(db,data,stage,{k:frozen[k] for k in deps},
                                  expected_intent_sha,validate=validators[stage])
            c.need(actual==row, "local receipt drift")
        c.need(callable(external_authority) and external_authority(row) is True,
               "unresolved external receipt authority")
        checked[stage]=True
        return True
    initial = {}
    for stage in frozen:
        resolve(stage, initial)
    def verify(row):
        key = row.get("stage")
        return key in frozen and row == frozen[key] and resolve(key, {})
    return verify
