"""Actual sealed review/plan artifacts and lookup from controlled callback.
No actual LLM invocation/authority. Failure preserves independently valid assets."""
import tempfile,pathlib,unittest,sys,json
from unittest.mock import patch
import numpy as np
import soundfile as sf
P=pathlib.Path
sys.path.insert(0,str(P(__file__).resolve().parents[1]))
import sap,projection,semantic,unified,catalog,features
from test_semantic import TestSemantic
CONTRACT=P(__file__).resolve().parents[3]/"docs/architecture/v020/song-assets"
class TestSemanticPackage(unittest.TestCase):
    def test_sealed_pair_and_failed_callback(self):
        with tempfile.TemporaryDirectory() as td:
            root=P(td);R=44100;t=np.arange(3*R)/R
            src=root/"source.wav";sf.write(src,.15*np.sin(2*np.pi*440*t),R)
            h=sap.file_sha(src);db=unified.open_db(root/"ledger.sqlite")
            try:
                _,key=unified.stage(db,"fixture",h,"acoustic",{"fixture":"actual"},lambda:features.basic(src))
                stages=projection.NativeStages(db,h,{"acoustic":key},unified.identity)
                calls=[]
                def callback(raw):
                    req=json.loads(raw);calls.append(req)
                    _,out=TestSemantic().fixture()
                    ev=req["evidence"];card=next(c for c in ev["cards"] if c["facts"].get("metric")=="rms_linear")
                    ref={k:card[k] for k in ("artifact_id","locator","start_frame","end_frame")}
                    rev,ad=out["review"],out["adaptation"]
                    rev.update(content_sha256=h,review_profile_sha256=req["profile_sha256"],run_provenance_id=req["run_provenance_id"])
                    ad.update(content_sha256=h,profile_sha256=req["profile_sha256"],run_provenance_id=req["run_provenance_id"])
                    rev["findings"][0].update(dimension="production",statement="Candidate level interpretation",rationale="RMS card only",evidence=[dict(ref,role="SUPPORT")])
                    ad["plans"][0].update(evidence=[ref],asset_ids=[card["artifact_id"]])
                    return sap.canonical(out),{"fixture":True}
                def runner(call):
                    return semantic.TextRunner(call,provider="fixture",model="controlled-response",run_id="fixture-run",target_languages=["zh"],scope="CONTROLLED_FIXTURE")
                def build(name,run):
                    b=projection.Builder(root/name,src,"synthetic",CONTRACT,"1"*40,sap.file_sha(P(unified.__file__).parent/"SHA256SUMS"),stages,profile="analysis")
                    b.meta["language"]="my";b.project()
                    return b.finish(root/"published",semantic_runner=run)
                good=build("good",runner(callback));self.assertEqual(len(calls),1)
                self.assertEqual(sap.verify(good),good.name)
                self.assertTrue((good/"evidence/song-review.json").is_file())
                self.assertTrue((good/"evidence/creative-adaptation.json").is_file())
                self.assertEqual(sap.read_json(good/"evidence/semantic-run.json")["profile"]["scope"],"CONTROLLED_FIXTURE")
                catalog.register(db,good);hits=catalog.lookup(db,"CROSS_LANGUAGE_COVER",target_language="zh")
                self.assertEqual(len(hits),1)
                p=catalog.resolve(db,hits[0]["content_sha256"],hits[0]["build_id"],hits[0]["part_id"])
                self.assertEqual(p,good)
                self.assertIn("Candidate adaptation",(good/"manifest.md").read_text())
                def bad(raw):raise TimeoutError("controlled fixture timeout")
                failed=build("failed",runner(bad))
                self.assertEqual(sap.verify(failed),failed.name)
                self.assertTrue((failed/"features/acoustic.npz").is_file())
                self.assertFalse((failed/"evidence/song-review.json").exists())
                self.assertEqual(sap.read_json(failed/"evidence/semantic-attempt.json")["error_type"],"TimeoutError")
                with self.assertRaises(ValueError):
                    semantic.TextRunner(callback,provider="provider",model="model",run_id="run",target_languages=["zh"],scope="AUTHORIZED_TEXT_LLM")
            finally:db.close()
