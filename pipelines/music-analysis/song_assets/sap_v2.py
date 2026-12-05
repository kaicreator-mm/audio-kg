"""SAP v2 initial technical successor, anchored to an immutable v1 package.

No provider invocation, rights grant, independent musical truth or training.
The external content-addressed sidecar leaves the strict v1 inventory untouched.
"""
import json
import os
from pathlib import Path
import tempfile

import sap
import control_view

FORMAT = "sap-v2-technical/1"
RELATION_RECIPE = {"kind": "section-to-control-or-part", "intervals": "half-open-source-frame",
                   "points": "contained-iff-start<=point<end", "semantics": "geometry-only"}
RELATION_RECIPE_SHA = sap.digest(sap.canonical(RELATION_RECIPE))
MAX_RELATIONS = 24000


def task_identity(anchor, kind, start, end, input_manifest, recipe_sha):
    """Structural identity only. It does not authorize inference or transfer."""
    for key in ("content_sha256", "build_id", "seal_sha256"):
        sap.need(sap.pin(anchor[key]), "invalid source anchor")
    sap.need(type(anchor["sample_rate_hz"]) is int and anchor["sample_rate_hz"] > 0, "source rate")
    sap.need(type(anchor["source_frame_count"]) is int and anchor["source_frame_count"] > 0, "source length")
    sap.interval(start, end, anchor["source_frame_count"])
    sap.need(end is not None and isinstance(kind, str) and bool(kind) and sap.pin(recipe_sha), "task scope")
    sap.need(isinstance(input_manifest, dict) and all(isinstance(k, str) and sap.pin(v)
             for k, v in input_manifest.items()), "input manifest pins")
    result = {"format": "sap-v2-task/1", "source": dict(anchor), "kind": kind,
              "start_frame": start, "end_frame": end, "inputs": dict(input_manifest),
              "recipe_sha256": recipe_sha}
    result["task_sha256"] = sap.digest(sap.canonical(result))
    return result


def _endpoint(anchor, observation_id, record_id, kind, start, end, state):
    return {"build_id": anchor["build_id"], "observation_id": observation_id,
            "record_id": record_id, "kind": kind, "start_frame": start,
            "end_frame": end, "source_state": state}


def _relation(section, target):
    a, b = section["start_frame"], section["end_frame"]
    x, y = target["start_frame"], target["end_frame"]
    if b is None:
        return None
    if y is None:
        if not a <= x < b:
            return None
        lo, hi, predicate = x, None, "contains"
    else:
        lo, hi = max(a, x), min(b, y)
        if lo >= hi:
            return None
        predicate = "contains" if a <= x and y <= b else "overlaps"
    result = {"predicate": predicate, "from": section, "to": target,
              "start_frame": lo, "end_frame": hi, "state": "MEASURED_GEOMETRY",
              "scope": "TEMPORAL_ONLY_NOT_MUSICAL_ALIGNMENT",
              "recipe_sha256": RELATION_RECIPE_SHA,
              "evidence": [section["observation_id"], target["observation_id"]]}
    result["id"] = sap.digest(sap.canonical(result))
    return result


def derive_technical(package, expected_seal, *, start_frame=0, end_frame=None):
    """Read actual retained controls/parts; never modify the sealed package."""
    root = Path(package)
    view = control_view.read_controls(root, expected_seal, start_frame=start_frame, end_frame=end_frame)
    anchor = {k: view[k] for k in ("content_sha256", "build_id", "seal_sha256",
                                   "sample_rate_hz", "source_frame_count")}
    db = sap.ro(root / "manifest.sqlite")
    try:
        components = {k: {"status": s, "reason": r}
                      for k, s, r in db.execute("select key,status,reason from component order by key")}
        artifact_pins = dict(db.execute("select id,sha256 from artifact"))
        provenance = {k: json.loads(d) for k, d in db.execute("select id,descriptor_json from provenance")}
        rows = list(db.execute("select id,artifact_id,kind,start_frame,end_frame,locator_json,state "
                               "from part where start_frame is not null order by id"))
    finally:
        db.close()
    observations = []
    endpoints = []
    inputs = {"v1-seal": expected_seal}
    start, end = view["start_frame"], view["end_frame"]

    def add_observation(kind, aid, records, state):
        raw_pin = artifact_pins[aid]
        inputs["artifact:" + aid] = raw_pin
        entry = {"format": "sap-v2-observation/1", "source": dict(anchor),
                 "kind": kind, "role": "RETAINED_V1", "artifact_id": aid,
                 "raw_sha256": raw_pin, "availability": state,
                 "semantic_state": "RETAINED_SOURCE_STATE_NOT_NEW_TRUTH",
                 "start_frame": start, "end_frame": end, "records": records}
        entry["id"] = sap.digest(sap.canonical(entry))
        observations.append(entry)
        for z in records:
            endpoints.append(_endpoint(anchor, entry["id"], z["id"], kind,
                                       z["start_frame"], z["end_frame"], z["state"]))

    for kind, item in sorted(view["events"].items()):
        sap.need(artifact_pins[item["artifact_id"]] == item["artifact_sha256"], "control pin")
        records = []
        for rec in item["records"]:
            p = provenance[rec["provenance_id"]]
            records.append(dict(rec, provenance_sha256=sap.digest(sap.canonical(p))))
        add_observation(kind, item["artifact_id"], records, view["availability"][kind])

    parts_by_artifact = {}
    for ident, aid, kind, a, b, locator, state in rows:
        sap.interval(a, b, anchor["source_frame_count"])
        if not (start <= a < end if b is None else a < end and b > start):
            continue
        parts_by_artifact.setdefault(aid, []).append(
            {"id": ident, "kind": kind, "start_frame": a, "end_frame": b,
             "locator": json.loads(locator), "state": state})
    for aid, records in sorted(parts_by_artifact.items()):
        add_observation("part", aid, records, "PRESENT")

    sections = [e for e in endpoints if e["kind"] == "section" and e["end_frame"] is not None]
    targets = [e for e in endpoints if e["kind"] != "section"]
    # Bound even candidate pair work; callers can request a smaller source window.
    sap.need(len(sections) * len(targets) <= 1000000, "relationship pair budget; narrow source window")
    relations = []
    for section in sections:
        for target in targets:
            rel = _relation(section, target)
            if rel is not None:
                sap.need(len(relations) < MAX_RELATIONS, "relationship output budget")
                relations.append(rel)
    result = {"format": FORMAT, "source": anchor,
              "task": task_identity(anchor, "technical-geometry", start, end, inputs, RELATION_RECIPE_SHA),
              "production": {"status": "PARTIAL", "legacy_status": view["package_status"],
                             "components": components, "control_availability": view["availability"]},
              "learning": {"status": "NOT_RUN"}, "observations": observations,
              "relations": relations, "acceptedClaims": 0}
    # Detect any changed package during reads before returning.
    sap.verify(root, expected_seal=expected_seal)
    return result


def publish_technical(package, expected_seal, destination, *, start_frame=0, end_frame=None):
    """Atomically publish a content-addressed external sidecar; no overwrite."""
    root, dest = Path(package).resolve(), Path(destination).resolve()
    sap.need(root != dest and root not in dest.parents, "sidecar must be outside legacy package")
    result = derive_technical(root, expected_seal, start_frame=start_frame, end_frame=end_frame)
    data = sap.canonical(result)
    pin = sap.digest(data)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / (pin + ".json")
    with tempfile.NamedTemporaryFile(dir=dest, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        try:
            os.link(tmp, target)
        except FileExistsError:
            sap.need(not target.is_symlink() and target.is_file() and target.read_bytes() == data,
                     "existing sidecar differs")
    finally:
        tmp.unlink()
    return target, pin


def verify_technical(package, expected_seal, path, expected_sidecar_sha):
    """Reconstruct against the legacy seal, not merely trust sidecar contents."""
    path = Path(path)
    sap.need(sap.pin(expected_sidecar_sha) and path.is_file() and not path.is_symlink()
             and sap.file_sha(path) == expected_sidecar_sha, "sidecar digest")
    data = sap.read_json(path)
    sap.need(data["format"] == FORMAT, "sidecar format")
    task = data["task"]
    actual = derive_technical(package, expected_seal, start_frame=task["start_frame"],
                              end_frame=task["end_frame"])
    sap.need(path.read_bytes() == sap.canonical(actual), "sidecar reconstruction mismatch")
    return actual
