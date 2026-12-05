"""P01 bounded v2 planning seam; no dispatch, ledger replacement or publication.

Reuse S02 role/profile, canonical identity and technical-alignment validation.
A draft plan is deliberately not a production execution intent.
"""
import hashlib
import pathlib
import sap_v2_contract as c

FORMAT = "audio-kg-pipeline-intent/2"
CORE = {
    "prepare": (),
    "demucs": ("prepare",),
    "mix_cpu": ("prepare",),
    "stem_cpu": ("demucs",),
    "semantic": ("prepare",),
    "local_asr": ("stem_cpu",),
}
TECHNICAL = ("prepare", "demucs", "stem_cpu")
TERMINALS = {"DONE", "FAILED", "NOT_RUN", "BLOCKED"}


def digest(value):
    return hashlib.sha256(c.canonical(value)).hexdigest()


def source_identity(path, expected_sha, source_ref, group):
    """Hash actual bytes; group metadata never deduplicates different recordings."""
    path = pathlib.Path(path)
    c.need(path.is_file() and not path.is_symlink() and path.stat().st_size > 0
           and c.pin(expected_sha) and c.file_sha(path) == expected_sha, "source bytes")
    c.need(isinstance(source_ref, str) and source_ref and isinstance(group, dict)
           and set(group) <= {"work", "recording", "language"}, "source metadata")
    c.need(all(isinstance(x, str) and x for x in group.values()), "source group")
    return dict(content_sha256=expected_sha, bytes=path.stat().st_size,
                source_ref=source_ref, group=dict(group))


def draft(source, profile_name, budgets, *, semantic=True, local_asr=False,
          exclusions=None, applicability=None):
    c.need(set(source) == {"content_sha256", "bytes", "source_ref", "group"}
           and c.pin(source["content_sha256"]) and type(source["bytes"]) is int
           and source["bytes"] > 0, "source descriptor")
    required_budgets = {"cpu_seconds", "gpu_seconds", "storage_bytes",
                        "provider_calls", "provider_timeout_seconds"}
    c.need(set(budgets) == required_budgets and all(type(v) is int and v >= 0
           for v in budgets.values()) and budgets["cpu_seconds"] > 0
           and budgets["storage_bytes"] > 0, "budgets")
    c.need(type(semantic) is bool and type(local_asr) is bool, "lane selection")
    c.need(not semantic or budgets["provider_calls"] > 0 and budgets["provider_timeout_seconds"] > 0,
           "provider budget")
    c.need(not local_asr or budgets["gpu_seconds"] > 0, "shadow budget")
    stages = {k: list(v) for k, v in CORE.items()
              if (k != "semantic" or semantic) and (k != "local_asr" or local_asr)}
    c.need(budgets["gpu_seconds"] > 0, "separation budget")
    return dict(format=FORMAT, kind="DRAFT", source=source,
                profile=c.profile(profile_name, source["content_sha256"], exclusions or {}, applicability),
                budgets=dict(budgets), stages=stages,
                omitted={k: "NOT_RUN" for k in CORE if k not in stages})


def freeze(plan, recipe_pins, decisions, rights, qualify, authorize, applicability=None):
    """Bind all selected recipes and scoped authority before actual dispatch.

    qualify(stage, recipe_sha, decision_sha) resolves actual accepted recipe;
    authorize(source_sha, use, receipt_sha) resolves actual scoped permission.
    """
    c.need(plan.get("format") == FORMAT and plan.get("kind") == "DRAFT", "draft intent")
    stages = plan["stages"]
    expected_draft = draft(plan["source"], plan["profile"]["name"], plan["budgets"],
                           semantic="semantic" in stages, local_asr="local_asr" in stages,
                           exclusions=plan["profile"]["excluded"], applicability=applicability)
    c.need(plan == expected_draft, "draft contract drift")
    expected = {k: list(v) for k,v in CORE.items() if k in stages}
    c.need(stages == expected and set(TECHNICAL) | {"mix_cpu"} <= set(stages)
           and plan["omitted"] == {k:"NOT_RUN" for k in CORE if k not in stages}, "stage topology")
    c.need(set(recipe_pins) == set(decisions) == set(stages), "recipe coverage")
    for stage in stages:
        c.need(c.pin(recipe_pins[stage]) and c.pin(decisions[stage]) and qualify is not None
               and qualify(stage, recipe_pins[stage], decisions[stage]) is True, "unqualified recipe")
    usages = {"analysis"} | ({"external_processing"} if "semantic" in stages else set())
    c.need(set(rights) == usages, "execution rights scope")
    for use, receipt in rights.items():
        c.need(c.pin(receipt) and authorize is not None and
               authorize(plan["source"]["content_sha256"], use, receipt) is True, "unresolved execution right")
    result = dict(plan, kind="PRODUCTION_INTENT", recipes=dict(recipe_pins),
                  decisions=dict(decisions), rights=dict(rights))
    # Canonical immutable serialization; no final build, seal or response yet.
    return c.canonical(result)


def load_intent(data):
    import json
    p=json.loads(data)
    c.need(p.get("format")==FORMAT and p.get("kind")=="PRODUCTION_INTENT"
           and c.canonical(p)==data, "intent bytes")
    return p


def ready(data, receipts, verify, *, expected_intent_sha):
    """Read actual authenticated prior stage receipts; no status-only reuse."""
    plan=load_intent(data)
    intent_sha=hashlib.sha256(data).hexdigest()
    c.need(c.pin(expected_intent_sha) and intent_sha==expected_intent_sha, "intent anchor")
    c.need(set(receipts)<=set(plan["stages"]), "unexpected receipt")
    for stage,row in receipts.items():
        c.need(set(row)=={"intent_sha256","stage","recipe_sha256","status","receipt_sha256"}
               and row["intent_sha256"]==intent_sha and row["stage"]==stage
               and row["recipe_sha256"]==plan["recipes"][stage] and row["status"] in TERMINALS
               and c.pin(row["receipt_sha256"]) and verify is not None
               and verify(row) is True, "invalid stage receipt")
        if row["status"]=="DONE":
            c.need(all(receipts.get(d,{}).get("status")=="DONE"
                       for d in plan["stages"][stage]), "missing prerequisite receipt")
    return sorted(k for k,deps in plan["stages"].items() if k not in receipts
                  and all(receipts.get(d,{}).get("status")=="DONE" for d in deps))


def technical_receipts(data, receipts, verify, *, expected_intent_sha):
    """Selected technical scope remains independent of semantic/local ASR terminal state."""
    ready(data, receipts, verify, expected_intent_sha=expected_intent_sha)
    c.need(all(receipts.get(k,{}).get("status")=="DONE" for k in TECHNICAL),
           "incomplete technical scope")
    return {k:receipts[k]["receipt_sha256"] for k in TECHNICAL}
