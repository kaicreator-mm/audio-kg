"""Actual encoded audio + original native producer/knowledge context -> SAP.
Synthetic test source; no production guard bypass beyond isolated fixture."""
import tempfile,pathlib,types,unittest,subprocess
from unittest.mock import patch
import numpy as np
import soundfile as sf
import sys
P=pathlib.Path
sys.path.insert(0,str(P(__file__).resolve().parents[1]))
import sap,projection,unified,language_profile as lp
from source_clock import NativeClock
from knowledge_consumption import runtime as kr
CONTRACT=P(__file__).resolve().parents[3]/"docs/architecture/v020/song-assets"
class TestNativeClock(unittest.TestCase):
    def test_mp3_actual_producer_context_and_seal(self):
        with tempfile.TemporaryDirectory() as td:
            root=P(td);src=root/"source.wav";mp3=root/"source.mp3";R=44100
            t=np.arange(3*R)/R
            sf.write(src,.15*np.sin(2*np.pi*261.626*t)+.12*np.sin(2*np.pi*329.628*t)+.08*np.sin(2*np.pi*391.995*t),R)
            subprocess.run(["ffmpeg","-v","error","-i",str(src),"-c:a","libmp3lame","-q:a","3",str(mp3)],check=True,timeout=30)
            h=sap.file_sha(mp3);clock=NativeClock(mp3,h)
            self.assertEqual(clock.timeline["frame_count"],3*R)
            self.assertEqual(clock.timeline["sample_rate_hz"],R)
            profile=lp.load(P(unified.__file__).parent/"profiles/en.json");kg=kr.load()
            x=types.SimpleNamespace(mode="cpu",root=root,date=None,profile=profile,knowledge=kg,asr=[])
            db=unified.open_db(root/"ledger.sqlite")
            try:
                with patch("unified.guard"):
                    got=unified.track(db,"fixture",mp3,root,x,{"cpu_packages":{"scope":"fixture"},"ffmpeg":"actual"})
                self.assertEqual(got,h)
                native=projection.NativeStages.from_context(db,h,x.last_context_identity,kg,profile)
                b=projection.Builder(root/"staging",mp3,"synthetic-mp3",CONTRACT,"1"*40,sap.file_sha(P(unified.__file__).parent/"SHA256SUMS"),native,profile="analysis",source_clock=clock)
                b.project();dest=b.finish(root/"published")
                self.assertEqual(sap.verify(dest),dest.name)
                link=sap.read_json(dest/"evidence/stage-links.json")
                self.assertEqual(link["context_identity"],x.last_context_identity)
                self.assertEqual(set(link["stages"]),{"acoustic","harmony_structure","production"})
                self.assertEqual(link["context_binding"]["measurements"],{k:{"identity":v["identity"],"payload_sha256":v["payload_sha256"]} for k,v in link["stages"].items()})
                plan=sap.read_json(dest/"evidence/build-plan.json")
                self.assertEqual(plan["input_pins"]["native_clock"],clock.receipt)
                self.assertEqual(plan["timeline"]["frame_count"],3*R)
                index=sap.ro(dest/"manifest.sqlite")
                try:part=index.execute("select id from part where component_key='intervals' and kind='SECTION'").fetchone()[0]
                finally:index.close()
                with self.assertRaisesRegex(ValueError,"original unavailable"):projection.read_interval(dest,part)
                y,S=projection.read_interval(dest,part,source_path=mp3)
                self.assertEqual((len(y),S),(3*R,R))
                self.assertTrue(np.isfinite(y).all())
                # Fail closed if original context bytes are rewritten.
                with db:db.execute("update stage set payload='{}' where name='knowledge_context'")
                with self.assertRaises(ValueError):native.snapshot()
                # Source drift must fail receipt resolution.
                mp3.write_bytes(mp3.read_bytes()+b"changed")
                with self.assertRaisesRegex(ValueError,"source drift"):clock.check_source(mp3)
            finally:db.close()
    def test_reject_wrong_source_pin(self):
        with tempfile.TemporaryDirectory() as td:
            p=P(td)/"source.wav";sf.write(p,np.zeros(44100),44100)
            with self.assertRaisesRegex(ValueError,"source pin"):NativeClock(p,"0"*64)
