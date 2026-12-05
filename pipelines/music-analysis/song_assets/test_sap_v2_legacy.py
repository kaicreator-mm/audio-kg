"""S02 compatibility witnesses using actual v1 publisher and renderer.

Generated synthetic source and stems; not a production song or provider run.
"""
import hashlib
import json
import pathlib
import shutil
import sqlite3
import tempfile
import unittest

import sap
import sap_v2_contract as c
from test_sap import fixture, CONTRACT


class LegacyComposition(unittest.TestCase):
    def test_actual_sealed_legacy_and_staged_consumer(self):
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t)
            stage=root/"old-stage"
            desc,summaries,parts=fixture(stage)
            legacy=sap.publish(stage,root/"published",desc,summaries,parts,CONTRACT,
                               source_path=root/"source.wav")
            before={p.relative_to(legacy).as_posix():c.file_sha(p)
                    for p in legacy.rglob("*") if p.is_file()}
            identity=c.legacy_identity(legacy,before["seal.json"])
            self.assertEqual(identity["build_id"],legacy.name)
            with self.assertRaisesRegex(ValueError,"seal anchor"):
                c.legacy_identity(legacy,"0"*64)

            # External descriptor is pinned to the verified old identity;
            # no file is added to the legacy package or its strict inventory.
            extension=c.canonical(dict(format="s02-fixture-extension/2",base=identity))
            extension_hash=hashlib.sha256(extension).hexdigest()
            def resolve(base,ext):
                return (base==before["seal.json"] and ext==extension_hash
                        and json.loads(extension)["base"]==c.legacy_identity(legacy,base))
            self.assertEqual(c.compatibility(before["seal.json"],False,extension_hash,resolve),
                             "IMMUTABLE_EXTENSION")
            with self.assertRaisesRegex(ValueError,"unbound extension"):
                c.compatibility(before["seal.json"],False,"0"*64,resolve)
            self.assertEqual(c.compatibility(before["seal.json"],True,None,None),"SUCCESSOR_REQUIRED")

            # An actual separate staged copy may carry the new output contract;
            # old seal is not reused as a new seal. S04 owns final publication.
            new=root/"successor-stage"
            shutil.copytree(legacy,new)
            for name in ("seal.json","manifest.md"):
                (new/name).unlink()
            db=sqlite3.connect(new/"manifest.sqlite")
            try:
                plan=c.profile("analysis",identity["source_sha256"],{})
                rows={role:dict(status="NOT_RUN",reason="fixture not produced in this role",
                                artifact_id=None,witness_sha256=None) for role in c.ROLES}
                md=new/"metadata.json"
                rows["metadata"]=dict(status="AVAILABLE",reason=None,artifact_id="metadata",
                                      witness_sha256=c.file_sha(md))
                summary=json.loads(db.execute("select summary_json from package").fetchone()[0])
                summary["sap_v2_output"]=c.output_descriptor(plan,rows)
                db.execute("update package set summary_json=?",(c.canonical(summary).decode(),))
                db.commit()
            finally:
                db.close()
            def fitness(role,predicate,path,source,clock,witness):
                return (role=="metadata" and predicate=="source_identity"
                        and json.loads(path.read_bytes())["content_sha256"]==source
                        and clock["frame_count"]==48000 and witness==c.file_sha(path))
            indexed=c.read_indexed_output(new,fitness)
            self.assertEqual(indexed["status"],"PARTIAL")
            self.assertEqual(indexed["roles"]["metadata"]["path"],"metadata.json")
            composed=c.render_indexed_manifest(new,fitness)
            self.assertIn(b"# Song asset manifest",composed)
            self.assertIn(b"## SAP v2 output coverage",composed)
            self.assertIn(b"metadata (L0): AVAILABLE",composed)
            self.assertEqual(composed,c.render_indexed_manifest(new,fitness))
            self.assertFalse((new/"seal.json").exists())
            # Original v1 readback and playable bytes remain exact.
            self.assertEqual(c.legacy_identity(legacy,before["seal.json"]),identity)
            self.assertEqual(before,{p.relative_to(legacy).as_posix():c.file_sha(p)
                                     for p in legacy.rglob("*") if p.is_file()})
            with sap.sf.SoundFile(legacy/"audio/vocals.flac") as audio:
                self.assertEqual(len(audio.read(4410)),4410)


if __name__=="__main__":
    unittest.main()
