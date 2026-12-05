"""P01 read-only binding of versioned selections to an actual adapted decision.

Research selection is not execution authority. No new ledger or service.
The consuming authority supplies the exact current selection and decision pins.
"""
import hashlib
import json
import sap_v2_contract as c

ADAPTED_DECISION = "audio-kg-adapted-stage-decision/1"
BASE_SELECTION = "audio-kg-r7-qualification-selection/1"
STAGE_SELECTIONS = {
    "prepare": ("R01",),
    "demucs": ("R01", "R01Q"),
    "mix_cpu": ("R02", "R02A"),
    "stem_cpu": ("R02", "R02A", "R02B"),
    "semantic": ("R03", "R03Q"),
    "local_asr": ("R03",),
}

def pinned_object(raw, expected_sha):
    c.need(isinstance(raw, bytes) and c.pin(expected_sha) and
           hashlib.sha256(raw).hexdigest()==expected_sha, "qualification byte pin")
    def unique(pairs):
        out={}
        for k,v in pairs:
            c.need(k not in out, "duplicate qualification key")
            out[k]=v
        return out
    obj=json.loads(raw, object_pairs_hook=unique)
    c.need(isinstance(obj,dict),"qualification object")
    return obj

def baseline_selection(raw, expected_sha, expected_task):
    obj=pinned_object(raw,expected_sha)
    c.need(obj.get("format")==BASE_SELECTION and obj.get("task")==expected_task and
           obj.get("status")=="SCOPED_RESEARCH_SELECTION_NOT_PRODUCTION_ADMISSION"
           and obj.get("acceptedClaims")==0, "baseline selection scope")
    cards=obj.get("cards")
    c.need(isinstance(cards,list) and cards and
           all(isinstance(r,dict) and r.get("id") and r.get("roles") and
               r.get("acceptance") and r.get("adapt_at") for r in cards), "selection cards")
    c.need(len({r["id"] for r in cards})==len(cards),"duplicate selection card")
    return obj

def resolver(selection_pins, read_blob, accept_adapted):
    """Use immutable, externally current pins; load actual bytes at use.

    accept_adapted(stage, recipe_sha, decision_sha, decision_bytes, selections)
    is the existing owning qualification/authority seam, not inferred from
    selection JSON. P01 cannot authorize production from baseline or a
    supplement report; decision and all exact selections must resolve.
    A minimal decision envelope pins stage, recipe, selections and evidence;
    its owning authority checks the actual evidence and current scope.
    """
    expected={k:dict(v) for k,v in selection_pins.items()}
    c.need(set(expected)<=set(STAGE_SELECTIONS),"unknown qualification stage")
    c.need(callable(read_blob) and callable(accept_adapted),"qualification authority")
    def qualify(stage, recipe_sha, decision_sha):
        c.need(stage in expected and c.pin(recipe_sha) and c.pin(decision_sha),
               "unresolved qualification scope")
        pins=expected[stage]
        c.need(set(pins)==set(STAGE_SELECTIONS[stage]) and all(c.pin(x) for x in pins.values()),
               "selection coverage")
        selected={}
        for task,sha in sorted(pins.items()):
            raw=read_blob(sha)
            obj=pinned_object(raw,sha)
            c.need(obj.get("task")==task,"selection task identity")
            if task in ("R01","R02","R03"):
                baseline_selection(raw,sha,task)
            selected[task]=(sha,raw)
        raw=read_blob(decision_sha)
        decision=pinned_object(raw,decision_sha)
        # A research selection cannot stand in for an actual adaptation decision.
        c.need(decision.get("format")!=BASE_SELECTION and
               decision.get("status")!="SCOPED_RESEARCH_SELECTION_NOT_PRODUCTION_ADMISSION"
               and decision_sha not in pins.values(), "research selection is not adapted authority")
        c.need(decision.get("format")==ADAPTED_DECISION and
               decision.get("stage")==stage and decision.get("recipe_sha256")==recipe_sha and
               decision.get("selection_sha256")==pins and decision.get("scope")=="PRODUCTION",
               "adapted decision binding")
        ev=decision.get("evidence_sha256")
        c.need(isinstance(ev,list) and ev and all(c.pin(x) for x in ev),
               "adapted evidence pins")
        for sha in ev:
            raw_evidence=read_blob(sha)
            c.need(isinstance(raw_evidence,bytes) and hashlib.sha256(raw_evidence).hexdigest()==sha,
                   "adapted evidence byte pin")
        return accept_adapted(stage,recipe_sha,decision_sha,raw,selected) is True
    return qualify
