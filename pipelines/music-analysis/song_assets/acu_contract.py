"""R4.1 A02: bounded ACU contract seam, never a renderer or registry.

Resolvers are supplied by the existing authority/registry adapters. This module
checks the contract; it cannot grant rights, dispatch or qualify an algorithm.
"""
import copy
import hashlib
import math
import re
import sap_v2_contract as sap

FORMAT = "audio-kg-acu-contract/1"
ROLES = {"source": {"audio"}, "reference": {"audio", "measurement"},
         "target": {"measurement", "control"}}
STATES = {"NO_CHANGE", "BLOCKED", "REJECTED", "EVALUATION_ONLY", "READY"}
RUN = {"NOT_RUN", "RENDERED", "FAILED", "ROLLED_BACK"}
QUALITY = {"NOT_ASSESSED", "PASS", "FAIL"}


def _shape(x, keys):
    sap.need(type(x) is dict and set(x) == set(keys.split()), "shape")


def _id(x):
    return type(x) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/@-]{0,191}", x) is not None


def _version(x):
    return type(x) is str and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", x) is not None


def _num(x):
    return type(x) in (int, float) and math.isfinite(x)


def digest(x):
    return hashlib.sha256(sap.canonical(x)).hexdigest()


def _pins(*xs):
    sap.need(all(sap.pin(x) for x in xs), "pin")


def _text(x):
    return type(x) is str and bool(x.strip()) and len(x) <= 512


def clock_id(source_sha256, pcm_sha256, geometry):
    _pins(source_sha256, pcm_sha256)
    sap.need(type(geometry) is dict, "clock")
    sap.clock_check(geometry)
    return digest(dict(source_sha256=source_sha256, pcm_sha256=pcm_sha256,
                       geometry=geometry))


def artifact(x, role):
    _shape(x, "role kind artifact_sha256 source_sha256 pcm_sha256 clock clock_id start_frame end_frame lineage_sha256 authority_ref")
    sap.need(x["role"] == role and role in ROLES and x["kind"] in ROLES[role], "artifact role/kind")
    _pins(x["artifact_sha256"], x["source_sha256"], x["pcm_sha256"], x["lineage_sha256"])
    sap.need(_id(x["authority_ref"]), "artifact authority ref")
    sap.need(x["clock_id"] == clock_id(x["source_sha256"], x["pcm_sha256"], x["clock"]), "clock identity")
    sap.need(type(x["end_frame"]) is int, "explicit support")
    sap.bounds(x["start_frame"], x["end_frame"], x["clock"])
    return x


def descriptor(d):
    _shape(d, "format capability_id contract_version implementation_id implementation_version implementation_pin registry_sha256 qualification_ref qualification_state problem when not_when input_roles output_kind parameters applicability_refs license_ref requirements_ref evidence_refs experience_refs latency_policy clock_policy budget_limits bypass_policy")
    sap.need(d["format"] == FORMAT and _id(d["capability_id"]) and _id(d["implementation_id"]), "identity")
    sap.need(_version(d["contract_version"]) and _version(d["implementation_version"]), "version")
    _pins(d["implementation_pin"], d["registry_sha256"])
    sap.need(d["qualification_state"] in ("DISCOVERED", "LIMITED", "QUALIFIED"), "qualification state")
    for k in ("qualification_ref", "license_ref", "requirements_ref"):
        sap.need(_id(d[k]), k)
    for k in ("problem", "when", "not_when"):
        sap.need(_text(d[k]), k)
    roles = d["input_roles"]
    sap.need(type(roles) is list and bool(roles) and roles[0] == "source" and
             all(type(r) is str and r in ROLES for r in roles) and len(set(roles)) == len(roles), "roles")
    sap.need(d["output_kind"] == "audio" and d["bypass_policy"] == "NO_CHANGE", "output/bypass")
    sap.need(d["clock_policy"] in ("IDENTITY", "EXPLICIT_MAP") and
             d["latency_policy"] in ("ZERO", "MEASURED"), "clock/latency")
    for k in ("applicability_refs", "evidence_refs", "experience_refs"):
        a = d[k]
        sap.need(type(a) is list and bool(a) and all(_id(x) for x in a) and len(set(a)) == len(a), k)
    p = d["parameters"]
    sap.need(type(p) is dict and len(p) <= 64, "parameters")
    for name, spec in p.items():
        sap.need(_id(name), "parameter name")
        _shape(spec, "unit minimum maximum default")
        sap.need(_id(spec["unit"]) and all(_num(spec[k]) for k in ("minimum", "maximum", "default")) and
                 spec["minimum"] <= spec["default"] <= spec["maximum"], "parameter range")
    budget(d["budget_limits"], d["budget_limits"])
    return digest(d)


def budget(value, limit):
    keys = "cpu_threads gpu_bytes memory_bytes disk_bytes timeout_seconds"
    _shape(value, keys)
    _shape(limit, keys)
    for k in keys.split():
        n, m = value[k], limit[k]
        minimum = 0 if k in ("gpu_bytes", "disk_bytes") else 1
        sap.need(type(n) is int and type(m) is int and minimum <= n <= m, "resource bound: " + k)


def _resolve(fn, *args):
    # No mutable alias to the checked contract; no truthy or exception-based pass.
    try:
        return callable(fn) and fn(*copy.deepcopy(args)) is True
    except Exception:
        return False


def plan(d, request=None, *, verify_registry=None, verify_artifact=None,
         authorize=None, verify_evidence=None, check_applicability=None):
    """READY means plan only. EVALUATION_ONLY is never a rendering permission."""
    def out(state, reason, bind=None):
        return dict(format=FORMAT, state=state, reason=reason, plan_sha256=bind,
                    execution_authority=False, publication=False,
                    production_adoption=False, run_status="NOT_RUN", quality_status="NOT_ASSESSED")
    if request is None:
        return out("NO_CHANGE", "no explicit request")
    try:
        d, r = copy.deepcopy(d), copy.deepcopy(request)
        dp = descriptor(d)
        _shape(r, "descriptor_sha256 implementation_pin registry_sha256 route mode scope artifacts parameters evidence_refs authority_ref resources")
        sap.need(r["descriptor_sha256"] == dp and r["implementation_pin"] == d["implementation_pin"] and
                 r["registry_sha256"] == d["registry_sha256"], "stale descriptor or implementation")
        sap.need(r["route"] == d["implementation_id"] and r["mode"] in ("EVALUATION_ONLY", "PLAN_RENDER"), "route/mode")
        sap.need(_id(r["scope"]) and _id(r["authority_ref"]), "scope/authority")
        sap.need(type(r["artifacts"]) is dict and set(r["artifacts"]) == set(d["input_roles"]), "artifact roles")
        for role, handle in r["artifacts"].items():
            artifact(handle, role)
        src = r["artifacts"]["source"]
        # A target is a control on this exact clock/support, not an arbitrary audio reference.
        if "target" in r["artifacts"]:
            target = r["artifacts"]["target"]
            sap.need(target["clock_id"] == src["clock_id"] and
                     src["start_frame"] <= target["start_frame"] < target["end_frame"] <= src["end_frame"], "target binding")
        sap.need(type(r["parameters"]) is dict and set(r["parameters"]) == set(d["parameters"]), "parameter set")
        for k, spec in d["parameters"].items():
            p = r["parameters"][k]
            _shape(p, "unit value")
            sap.need(p["unit"] == spec["unit"] and _num(p["value"]) and
                     spec["minimum"] <= p["value"] <= spec["maximum"], "parameter value/unit")
        budget(r["resources"], d["budget_limits"])
        sap.need(r["evidence_refs"] == d["evidence_refs"], "stale evidence refs")
        bind = digest(r)
    except (ValueError, TypeError, KeyError, OverflowError, AttributeError):
        return out("REJECTED", "invalid or stale contract")
    if not _resolve(verify_registry, d):
        return out("BLOCKED", "registry/qualification unresolved")
    if not all(_resolve(verify_artifact, role, h) for role, h in r["artifacts"].items()):
        return out("BLOCKED", "artifact unresolved")
    if not _resolve(verify_evidence, d, r):
        return out("BLOCKED", "evidence unresolved")
    if not _resolve(check_applicability, d, r):
        return out("BLOCKED", "applicability unresolved")
    if not _resolve(authorize, d, r):
        return out("BLOCKED", "scope or authority unresolved")
    if r["mode"] == "EVALUATION_ONLY":
        return out("EVALUATION_ONLY", "verified evaluation scope only", bind)
    if d["qualification_state"] != "QUALIFIED":
        return out("BLOCKED", "render plan requires qualified implementation scope")
    return out("READY", "bounded plan only; execution separately gated", bind)


def result_contract(report, *, verify_run=None, verify_quality=None):
    """Validate a receipt shape and independently resolve its claims.

    This is not an executor; caller resolvers own actual evidence and authority.
    """
    _shape(report, "plan_sha256 run_status quality_status run_receipt_sha256 quality_receipt_sha256")
    _pins(report["plan_sha256"])
    run, quality = report["run_status"], report["quality_status"]
    sap.need(run in RUN and quality in QUALITY, "result states")
    if run == "NOT_RUN":
        sap.need(report["run_receipt_sha256"] is None, "unexecuted run")
    else:
        _pins(report["run_receipt_sha256"])
        sap.need(_resolve(verify_run, report), "run receipt unresolved")
    if quality == "NOT_ASSESSED":
        sap.need(report["quality_receipt_sha256"] is None, "unassessed quality")
    else:
        sap.need(run == "RENDERED", "quality requires rendered run")
        _pins(report["quality_receipt_sha256"])
        sap.need(_resolve(verify_quality, report), "quality receipt unresolved")
    return dict(report, execution_authority=False, production_adoption=False, publication=False)
