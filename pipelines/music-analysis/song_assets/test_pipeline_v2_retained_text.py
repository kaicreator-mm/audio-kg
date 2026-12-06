"""Actual sealed local SAP, existing Drive prepare/validate/runner, no provider."""
import json,pathlib,tempfile,unittest
import numpy as np
import soundfile as sf
import sap,projection,unified,features,gemini_drive
import pipeline_v2_retained_text as retained
import test_semantic

CONTRACT=pathlib.Path(__file__).resolve().parents[3]/"docs/architecture/v020/song-assets"

class Retained(unittest.TestCase):
    def test_actual_sealed_text_file_import(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);R=44100
            source=root/"source.wav";sf.write(source,.15*np.sin(2*np.pi*440*np.arange(3*R)/R),R)
            h=sap.file_sha(source);db=unified.open_db(root/"ledger.sqlite")
            try:
                _,key=unified.stage(db,"fixture",h,"acoustic",{"fixture":"actual"},lambda:features.basic(source))
                stages=projection.NativeStages(db,h,{"acoustic":key},unified.identity)
                builder=projection.Builder(root/"stage",source,"synthetic",CONTRACT,"1"*40,
                    sap.file_sha(pathlib.Path(unified.__file__).parent/"SHA256SUMS"),stages,profile="analysis")
                builder.meta["language"]="my";builder.project()
                package=builder.finish(root/"published")
                seal=sap.file_sha(package/"seal.json")
                task=root/"task.json";task_sha=gemini_drive.prepare(package,seal,task,CONTRACT,"fixture-run",["zh"])
                req=sap.read_json(task)["request"];ev=req["evidence"]
                _,out=test_semantic.TestSemantic().fixture()
                card=next(c for c in ev["cards"] if c["facts"].get("metric")=="rms_linear")
                ref={k:card[k] for k in ("artifact_id","locator","start_frame","end_frame")}
                rev,ad=out["review"],out["adaptation"]
                rev.update(content_sha256=h,review_profile_sha256=req["profile_sha256"],run_provenance_id=req["run_provenance_id"])
                ad.update(content_sha256=h,profile_sha256=req["profile_sha256"],run_provenance_id=req["run_provenance_id"])
                rev["findings"][0].update(dimension="production",statement="Candidate level interpretation",rationale="RMS card only",evidence=[dict(ref,role="SUPPORT")])
                ad["plans"][0].update(evidence=[ref],asset_ids=[card["artifact_id"]])
                response=root/"response.json";response.write_bytes(sap.canonical(out))
                rh=sap.file_sha(response)
                args=(package,seal,task,task_sha,response,rh,CONTRACT)
                def authorize(raw):
                    z=json.loads(raw)
                    return (z["source_sha256"],z["seal_sha256"],z["task_sha256"],z["response_sha256"],z["scope"])==(h,seal,task_sha,rh,"RETAINED_TEXT_ONLY")
                kw=dict(expected_source_sha=h,authorize=authorize)
                report,children=retained.import_retained(*args,**kw)
                self.assertEqual(children["raw"],response.read_bytes())
                self.assertEqual(json.loads(report)["audio_access"],"NOT_USED")
                self.assertEqual(json.loads(report)["local_llm_calls"],0)
                self.assertEqual(retained.readback(*args,report,children,**kw),report)
                with self.assertRaises(ValueError):retained.import_retained(*args,**dict(kw,authorize=lambda _:False))
                with self.assertRaises(ValueError):retained.import_retained(*args,**dict(kw,expected_source_sha="0"*64))
                with self.assertRaises(ValueError):retained.readback(*args,report+b"x",children,**kw)
                response.write_bytes(response.read_bytes()+b" ")
                with self.assertRaises(ValueError):retained.import_retained(*args,**kw)
            finally:db.close()
if __name__=="__main__":unittest.main()
