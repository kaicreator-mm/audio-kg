"""R7 S02: versioned output roles and staged index validation.

No publisher, provider or claim admission. Domain-specific fitness and
authority resolvers are required; shape/hash checks alone are insufficient.
The legacy v1 index and seals are not modified.
"""
import hashlib
import json
import pathlib
import re
import sqlite3

FORMAT = "audio-kg-sap-output-contract/2"
COMPONENTS = (
    "metadata", "stems", "acoustic", "rhythm", "harmony", "melody", "lyrics",
    "timbre", "expression", "structure", "arrangement", "production",
    "semantic", "embeddings", "intervals", "evidence",
)
USAGES = ("analysis", "reference_generation", "voice_use", "training",
          "publication", "derivative_creation", "external_processing")

# component, layer, exact artifact paths, fitness predicate
ROLES = {
    "metadata": ("metadata", "L0", ("metadata.json",), "source_identity"),
    "quality": ("metadata", "L1", ("quality.json",), "quality_diagnostics"),
    "acoustic": ("acoustic", "L1", ("features/acoustic.npz",), "finite_units_coverage"),
    "beats": ("rhythm", "L2", ("events/beats.jsonl",), "pulse_candidates"),
    "chords": ("harmony", "L2", ("events/chords.jsonl",), "harmony_candidates"),
    "sections": ("structure", "L2", ("events/sections.jsonl",), "section_candidates"),
    "production": ("production", "L1", ("quality.json",), "mix_diagnostics"),
    "pitch": ("melody", "L1", ("features/pitch.npz",), "masked_f0"),
    "notes": ("melody", "L2", ("events/notes.jsonl",), "note_candidates"),
    "lyrics": ("lyrics", "L2", ("events/lyrics.jsonl",), "text_or_scoped_abstention"),
    "activity": ("arrangement", "L2", ("events/activity.jsonl",), "estimated_activity"),
    "timbre": ("timbre", "L1", ("features/timbre.npz",), "typed_timbre"),
    "expression": ("expression", "L2", ("events/expression.jsonl",), "expression_candidates"),
    "intervals": ("intervals", "L2", ("assets/intervals.jsonl",), "playable_regions"),
    "stage_links": ("evidence", "L0", ("evidence/stage-links.json",), "stage_provenance"),
    "review": ("semantic", "L3", ("evidence/song-review.json",), "professional_findings"),
    "adaptation": ("semantic", "L3", ("evidence/creative-adaptation.json",), "usable_plans"),
    "song_knowledge": ("semantic", "L3", ("evidence/song-knowledge.json",), "evidence_linked_knowledge"),
    "embeddings": ("embeddings", "L1", ("features/embeddings.npz",), "consumer_specific_embedding"),
    "dataset_receipt": ("evidence", "L4", ("evidence/data-receipt.json",), "derived_receipt_only"),
}
for track in ("vocals", "bass", "drums", "other"):
    ROLES["stem_" + track] = (
        "stems", "L1", ("audio/" + track + ".flac", "audio/" + track + ".wav"),
        "aligned_waveform",
    )

BASE = frozenset(("metadata", "quality", "acoustic", "beats", "chords",
                  "sections", "production", "stage_links"))
CONDITIONAL = frozenset(("pitch", "notes", "lyrics", "activity", "timbre",
                         "expression", "intervals", "stem_vocals", "stem_bass",
                         "stem_drums", "stem_other"))
PROFILES = {
    "analysis": BASE | {"pitch", "lyrics", "activity"},
    "generation-assets": BASE | CONDITIONAL | {"review", "adaptation", "song_knowledge"},
}
STATUS = {"AVAILABLE", "PARTIAL", "FAILED", "NOT_RUN", "NOT_APPLICABLE"}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def pin(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for data in iter(lambda: f.read(1048576), b""):
            h.update(data)
    return h.hexdigest()


def profile(name, source, exclusions, resolver=None):
    need(name in PROFILES and pin(source), "profile/source")
    required = PROFILES[name]
    need(isinstance(exclusions, dict) and set(exclusions) <= required & CONDITIONAL,
         "invalid applicability exclusion")
    for role, receipt in exclusions.items():
        need(pin(receipt) and resolver is not None and
             resolver(source, role, receipt) is True, "unresolved applicability")
    return dict(format=FORMAT, name=name, source_sha256=source,
                required=sorted(required - set(exclusions)), excluded=dict(exclusions),
                optional=sorted(set(ROLES) - required))


def clock_check(clock):
    need(set(clock) == {"sample_rate_hz", "frame_count", "source_channels"} and
         all(type(v) is int and v > 0 for v in clock.values()), "source clock")


def bounds(start, end, clock):
    clock_check(clock)
    need(type(start) is int and 0 <= start < clock["frame_count"] and
         (end is None or type(end) is int and start < end <= clock["frame_count"]),
         "frame bounds")


def safe_file(root, rel):
    need(isinstance(rel, str) and chr(92) not in rel and
         all(x not in ("", ".", "..") for x in rel.split("/")), "unsafe path")
    path = pathlib.Path(root)
    need(not path.is_symlink(), "package symlink")
    for x in rel.split("/"):
        path /= x
        need(not path.is_symlink(), "artifact symlink")
    need(path.is_file(), "missing artifact")
    return path


def output_descriptor(plan, roles):
    """Store in existing package.summary_json['sap_v2_output'] before sealing."""
    return dict(format=FORMAT, profile=plan, roles=roles,
                profile_sha256=hashlib.sha256(canonical(plan)).hexdigest())


def readback(root, plan, roles, fitness, applicability=None, rights=None, truth=None):
    """Read-only staged contract check, not publication/seal validation.

    fitness(role, predicate, actual_path, source, clock, witness_sha) must
    resolve the scoped typed consumer witness; a boolean is not itself evidence.
    """
    root = pathlib.Path(root)
    db = sqlite3.connect(safe_file(root, "manifest.sqlite").resolve().as_uri() +
                         "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        need(db.execute("pragma integrity_check").fetchone()[0] == "ok" and
             not db.execute("pragma foreign_key_check").fetchall(), "index integrity")
        db.execute("begin")
        p = db.execute("select * from package").fetchone()
        need(p is not None and pin(p["content_sha256"]) and
             p["accepted_claims"] == 0, "source identity")
        source = p["content_sha256"]
        clock = {k: p[k] for k in ("sample_rate_hz", "frame_count", "source_channels")}
        clock_check(clock)
        need(plan == profile(plan["name"], source, plan["excluded"], applicability),
             "profile drift")
        stored = json.loads(p["summary_json"]).get("sap_v2_output")
        need(stored == output_descriptor(plan, roles), "indexed output descriptor drift")
        components = {r["key"]: dict(r) for r in db.execute("select * from component")}
        need(set(components) == set(COMPONENTS), "component coverage")
        grants = {r["usage"]: dict(r) for r in db.execute("select * from rights")}
        need(set(grants) == set(USAGES), "rights coverage")
        for use, grant in grants.items():
            if grant["status"] == "PERMITTED":
                need(pin(grant["receipt_sha256"]) and rights is not None and
                     rights(source, use, grant["receipt_sha256"]) is True,
                     "unresolved indexed rights")
        artifacts = {r["id"]: dict(r) for r in db.execute("select * from artifact")}
        membership = {tuple(r) for r in db.execute("select component_key,artifact_id from component_artifact")}
        need({a for _, a in membership} == set(artifacts), "orphan artifact")
        for a in artifacts.values():
            path = safe_file(root, a["path"])
            need(pin(a["sha256"]) and path.stat().st_size == a["bytes"] and
                 file_sha(path) == a["sha256"], "artifact bytes")
        for r in db.execute("select * from part"):
            if r["start_frame"] is not None:
                bounds(r["start_frame"], r["end_frame"], clock)
            if r["state"] == "INDEPENDENTLY_VERIFIED":
                need(truth is not None and truth(dict(r)) is True, "unresolved verified knowledge")
        need(set(roles) == set(ROLES), "role state coverage")
        for role, row in roles.items():
            component, layer, paths, predicate = ROLES[role]
            need(set(row) == {"status", "reason", "artifact_id", "witness_sha256"}
                 and row["status"] in STATUS, "role descriptor")
            status, aid = row["status"], row["artifact_id"]
            if aid is not None:
                need(aid in artifacts and (component, aid) in membership and
                     artifacts[aid]["path"] in paths, "role artifact")
            if status == "AVAILABLE":
                need(row["reason"] is None and aid is not None and
                     artifacts[aid]["bytes"] > 0 and pin(row["witness_sha256"]),
                     "role availability")
                need(components[component]["status"] in {"AVAILABLE", "PARTIAL"} and
                     fitness is not None and fitness(
                         role, predicate, safe_file(root, artifacts[aid]["path"]),
                         source, clock, row["witness_sha256"]) is True, "role fitness unresolved")
            else:
                need(isinstance(row["reason"], str) and row["reason"].strip(),
                     "missing role reason")
                need(status != "NOT_APPLICABLE" or role in plan["excluded"],
                     "unqualified nonapplicability")
                need(aid is None or status in {"PARTIAL", "FAILED"}, "inactive output")
        need(all(roles[r]["status"] == "NOT_APPLICABLE" for r in plan["excluded"]),
             "excluded role state")
        missing = sorted(r for r in plan["required"] if roles[r]["status"] != "AVAILABLE")
        result = "PARTIAL" if missing else "COMPLETE"
        need(p["status"] != "COMPLETE" or result == "COMPLETE", "false completion")
        if p["status"] == "COMPLETE":
            need(all(components[ROLES[r][0]]["status"] == "AVAILABLE"
                     for r in plan["required"]), "complete component status")
        return dict(format=FORMAT, source_sha256=source, clock=clock,
                    status=result, missing_required=missing, profile=plan["name"],
                    roles={r: dict(roles[r], component=ROLES[r][0], layer=ROLES[r][1],
                                  path=artifacts[roles[r]["artifact_id"]]["path"]
                                  if roles[r]["artifact_id"] is not None else None)
                           for r in sorted(roles)})
    finally:
        db.close()


def snapshot(intent_sha, source_sha, clock, recipe_sha, audio, evidence, unavailable):
    """Canonical preseal bytes; independent of final plan/build/seal."""
    need(all(pin(x) for x in (intent_sha, source_sha, recipe_sha)), "snapshot identity")
    clock_check(clock)
    need(set(audio) == {"sha256", "bytes", "start_frame", "end_frame", "mapping_sha256"}
         and pin(audio["sha256"]) and pin(audio["mapping_sha256"])
         and type(audio["bytes"]) is int and audio["bytes"] > 0
         and audio["end_frame"] is not None, "audio binding")
    bounds(audio["start_frame"], audio["end_frame"], clock)
    need(isinstance(evidence, dict) and isinstance(unavailable, dict) and
         not set(evidence) & set(unavailable), "evidence identities")
    for key, row in evidence.items():
        need(isinstance(key, str) and key and set(row) == {"sha256", "provenance_sha256", "locator"}
             and pin(row["sha256"]) and pin(row["provenance_sha256"])
             and isinstance(row["locator"], str) and row["locator"], "evidence pin")
    need(all(isinstance(k, str) and k and isinstance(v, str) and v.strip()
             for k, v in unavailable.items()), "missing evidence reason")
    return canonical(dict(format="audio-kg-sap-preseal/2", intent_sha256=intent_sha,
                          source_sha256=source_sha, clock=clock, recipe_sha256=recipe_sha,
                          audio=audio, evidence=evidence, unavailable=unavailable))


def load_snapshot(data):
    obj = json.loads(data)
    need(snapshot(obj["intent_sha256"], obj["source_sha256"], obj["clock"],
                  obj["recipe_sha256"], obj["audio"], obj["evidence"],
                  obj["unavailable"]) == data, "snapshot bytes")
    return obj


def request(data, brief_sha, route, prompt_sha, schema_sha, components, limits,
            permission_sha, permission_resolver):
    obj = load_snapshot(data)
    need(all(pin(x) for x in (brief_sha, prompt_sha, schema_sha, permission_sha))
         and isinstance(route, str) and route, "request pins")
    need(isinstance(components, list) and components and len(components) == len(set(components))
         and set(components) <= set(COMPONENTS), "request components")
    need(set(limits) == {"audio_bytes", "audio_frames", "response_bytes", "calls", "timeout_seconds"}
         and all(type(x) is int and x > 0 for x in limits.values())
         and obj["audio"]["bytes"] <= limits["audio_bytes"]
         and obj["audio"]["end_frame"] - obj["audio"]["start_frame"] <= limits["audio_frames"],
         "request bounds")
    need(permission_resolver is not None and permission_resolver(
        obj["source_sha256"], "external_processing", permission_sha, obj["audio"], route)
         is True, "external scope unresolved")
    return canonical(dict(format="audio-kg-sap-request/2",
                          snapshot_sha256=hashlib.sha256(data).hexdigest(),
                          brief_sha256=brief_sha, route=route, prompt_sha256=prompt_sha,
                          schema_sha256=schema_sha, components=components, limits=limits,
                          permission_sha256=permission_sha))


def evidence_map(data, supplied, later):
    obj = load_snapshot(data)
    need(set(supplied) == set(obj["evidence"]) and not set(supplied) & set(later),
         "evidence mapping coverage")
    for k, row in supplied.items():
        need(set(row) == {"observation_id", "sha256"} and
             row["sha256"] == obj["evidence"][k]["sha256"] and
             isinstance(row["observation_id"], str) and row["observation_id"],
             "supplied evidence drift")
    for row in later.values():
        need(set(row) == {"observation_id", "sha256"} and pin(row["sha256"]) and
             isinstance(row["observation_id"], str) and row["observation_id"],
             "later evidence pin")
    return dict(supplied=supplied, later=later)


def technical_alignment(receipt, source, clock, required_phases, resolver):
    clock_check(clock)
    need(set(receipt) == {"source_sha256", "clock", "phases", "mapping_sha256", "receipt_sha256"}
         and pin(source) and receipt["source_sha256"] == source and receipt["clock"] == clock
         and pin(receipt["mapping_sha256"]) and pin(receipt["receipt_sha256"]),
         "alignment identity")
    need(bool(required_phases) and set(receipt["phases"]) == set(required_phases)
         and all(pin(x) for x in receipt["phases"].values()), "technical phase scope")
    need(resolver is not None and resolver(receipt) is True, "alignment authority unresolved")
    return True


def compatibility(base_seal, changes_core_wire, extension_hash, resolver):
    need(pin(base_seal) and type(changes_core_wire) is bool, "base seal")
    if changes_core_wire:
        return "SUCCESSOR_REQUIRED"
    need(pin(extension_hash) and resolver is not None and
         resolver(base_seal, extension_hash) is True, "unbound extension")
    return "IMMUTABLE_EXTENSION"


def render_role_summary(report):
    """Deterministic section for the human manifest, not a second manifest."""
    need(report["format"] == FORMAT, "report format")
    def escape(value):
        return "".join(chr(92)+ch if ch in chr(92)+"`*_{}[]()<>#!|" else ch
                       for ch in str(value).replace(chr(10), " ").replace(chr(13), " "))
    lines = ["## SAP v2 output coverage", "",
             "Profile: " + escape(report["profile"]),
             "Staged coverage: " + escape(report["status"]), ""]
    for key, row in sorted(report["roles"].items()):
        detail = row["path"] if row["reason"] is None else row["reason"]
        lines.append("- " + escape(key) + " (" + row["layer"] + "): " +
                     row["status"] + " — " + escape(detail))
    return (chr(10).join(lines)+chr(10)).encode("utf-8")


def read_indexed_output(root, fitness, applicability=None, rights=None, truth=None):
    """Consumer entry: recover the versioned descriptor from SQLite, not caller memory."""
    db = sqlite3.connect(safe_file(root, "manifest.sqlite").resolve().as_uri() +
                         "?mode=ro", uri=True)
    try:
        p = db.execute("select summary_json from package").fetchone()
        need(p is not None, "package missing")
        descriptor = json.loads(p[0]).get("sap_v2_output")
        need(isinstance(descriptor, dict) and descriptor.get("format") == FORMAT,
             "missing v2 descriptor")
    finally:
        db.close()
    return readback(root, descriptor["profile"], descriptor["roles"], fitness,
                    applicability, rights, truth)


def render_indexed_manifest(root, fitness, applicability=None, rights=None, truth=None):
    """S02 staged composition using existing v1 renderer; S04 owns final seal."""
    import sap
    root = pathlib.Path(root)
    path = safe_file(root, "manifest.sqlite")
    before = file_sha(path)
    report = read_indexed_output(root, fitness, applicability, rights, truth)
    db = sap.ro(path)
    try:
        result = sap.render(db) + b"\n" + render_role_summary(report)
    finally:
        db.close()
    need(before == file_sha(path), "index changed during rendering")
    return result


def legacy_identity(root, expected_seal):
    """Read and verify existing v1 package through its original verifier."""
    import sap
    root = pathlib.Path(root)
    need(pin(expected_seal), "legacy seal anchor")
    build = sap.verify(root, expected_seal=expected_seal)
    db = sap.ro(root / "manifest.sqlite")
    try:
        source, plan = db.execute("select content_sha256,plan_sha256 from package").fetchone()
    finally:
        db.close()
    return dict(source_sha256=source, plan_sha256=plan, build_id=build,
                seal_sha256=expected_seal)
