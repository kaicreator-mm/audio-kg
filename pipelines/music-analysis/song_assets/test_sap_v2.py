"""Scoped v2 tests using real synthetic v1 audio and sealed package readback."""
import copy
from pathlib import Path
import tempfile
import unittest

import soundfile as sf

import sap
import sap_v2
from test_sap import fixture, CONTRACT


class TestTechnicalSuccessor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        stage = self.root / "stage"
        desc, summaries, parts = fixture(stage)
        # The generic v1 fixture uses "beat"; native control_view indexes
        # the producer's canonical "beats" artifact ID.
        next(a for a in desc["artifacts"] if a["id"] == "beat")["id"] = "beats"
        desc["components"]["rhythm"]["artifacts"] = ["beats"]
        summaries["artifacts"]["beats"] = summaries["artifacts"].pop("beat")
        rel = "events/sections.jsonl"
        records = [
            dict(record_type="event", id="section-a", track="mix", kind="section",
                 start_frame=0, end_frame=24000, state="CANDIDATE", provenance_id="p",
                 value=dict(label=None, repeat_group=None, method="synthetic"), quality_flags=[]),
            dict(record_type="event", id="section-b", track="mix", kind="section",
                 start_frame=8000, end_frame=30000, state="CANDIDATE", provenance_id="p",
                 value=dict(label=None, repeat_group=None, method="synthetic"), quality_flags=[])
        ]
        path = stage / rel
        path.write_bytes(b"".join(sap.canonical(x) + b"\n" for x in records))
        desc["artifacts"].append(dict(id="sections", path=rel, sha256=sap.file_sha(path),
                                     bytes=path.stat().st_size, media_type="application/x-ndjson",
                                     provenance_id="p", waveform=None))
        desc["components"]["structure"].update(status="AVAILABLE", artifacts=["sections"], reason=None)
        summaries["components"]["structure"]["summary_json"]["artifact_count"] = 1
        summaries["artifacts"]["sections"] = dict(summary_md="Synthetic sections", summary_json={})
        self.package = sap.publish(stage, self.root / "published", desc, summaries, parts,
                                   CONTRACT, source_path=self.root / "source.wav")
        self.seal = sap.file_sha(self.package / "seal.json")

    def test_real_readback_and_legacy_unchanged(self):
        inventory = sap.inventory(self.package)
        path, pin = sap_v2.publish_technical(self.package, self.seal, self.root / "v2")
        data = sap_v2.verify_technical(self.package, self.seal, path, pin)
        self.assertEqual(data["acceptedClaims"], 0)
        self.assertEqual(data["production"]["status"], "PARTIAL")
        self.assertEqual(data["learning"]["status"], "NOT_RUN")
        self.assertEqual(data["source"]["build_id"], sap.verify(self.package, self.seal))
        self.assertEqual(sap.inventory(self.package), inventory)
        self.assertEqual(sap.file_sha(self.package / "seal.json"), self.seal)
        self.assertEqual(sap_v2.publish_technical(self.package, self.seal, self.root / "v2"), (path, pin))
        db = sap.ro(self.package / "manifest.sqlite")
        try:
            a, b = db.execute("select start_frame,end_frame from part where id='ref'").fetchone()
        finally:
            db.close()
        x, y = sap.map_interval(a, b, 48000, 48000, 44100, 44100)
        with sf.SoundFile(self.package / "audio/vocals.flac") as f:
            f.seek(x)
            self.assertEqual(len(f.read(y-x)), 4410)

    def test_geometry_and_missing_not_truth(self):
        data = sap_v2.derive_technical(self.package, self.seal)
        relations = {(x["from"]["record_id"], x["to"]["record_id"]): x for x in data["relations"]}
        self.assertNotIn(("section-a", "beat-1"), relations)  # half-open endpoint
        self.assertEqual(relations[("section-b", "beat-1")]["predicate"], "contains")
        self.assertEqual(relations[("section-a", "ref")]["predicate"], "contains")
        self.assertEqual(relations[("section-b", "ref")]["predicate"], "overlaps")
        self.assertEqual((relations[("section-b", "ref")]["start_frame"],
                          relations[("section-b", "ref")]["end_frame"]), (8000, 9600))
        self.assertTrue(all(x["scope"] == "TEMPORAL_ONLY_NOT_MUSICAL_ALIGNMENT" for x in data["relations"]))
        self.assertEqual(data["production"]["control_availability"]["chord"], "NOT_PRESENT")

    def test_tamper_and_wrong_seal(self):
        path, pin = sap_v2.publish_technical(self.package, self.seal, self.root / "v2")
        changed = copy.deepcopy(sap.read_json(path))
        changed["acceptedClaims"] = 1
        path.write_bytes(sap.canonical(changed))
        with self.assertRaises(ValueError):
            sap_v2.verify_technical(self.package, self.seal, path, pin)
        with self.assertRaises(ValueError):
            sap_v2.verify_technical(self.package, self.seal, path, sap.file_sha(path))
        with self.assertRaises(ValueError):
            sap_v2.derive_technical(self.package, "0"*64)
        with self.assertRaises(ValueError):
            sap_v2.publish_technical(self.package, self.seal, self.package / "sidecar")

    def test_task_identity_and_bounds(self):
        a = sap_v2.derive_technical(self.package, self.seal)
        b = sap_v2.derive_technical(self.package, self.seal, end_frame=10000)
        self.assertNotEqual(a["task"]["task_sha256"], b["task"]["task_sha256"])
        with self.assertRaises(ValueError):
            sap_v2.derive_technical(self.package, self.seal, end_frame=48001)


if __name__ == "__main__":
    unittest.main()
