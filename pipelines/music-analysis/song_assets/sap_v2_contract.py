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
    for x in rel.split("/"):
        path /= x
        need(not path.is_symlink(), "artifact symlink")
    need(path.is_file(), "missing artifact")
    return path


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
        p = db.execute("select * from package").fetchone()
        need(p is not None and pin(p["content_sha256"]) and
             p["accepted_claims"] == 0, "source identity")
        source = p["content_sha256"]
        clock = {k: p[k] for k in ("sample_rate_hz", "frame_count", "source_channels")}
        clock_check(clock)
        need(plan == profile(plan["name"], source, plan["excluded"], applicability),
             "profile drift")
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
        return dict(format=FORMAT, source_sha256=source, clock=clock,
                    status=result, missing_required=missing)
    finally:
        db.close()
