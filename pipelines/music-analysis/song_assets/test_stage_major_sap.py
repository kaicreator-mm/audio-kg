"""Use actual CPU producer payloads and a controlled R29 coordinator fixture.
Tests the existing serving seam plus SAP publication, not actual model execution."""
import pathlib,tempfile,unittest,sys,types,json
from unittest.mock import patch
import numpy as np
import soundfile as sf
P=pathlib.Path
sys.path.insert(0,str(P(__file__).resolve().parents[1]))
import sap,unified,lifecycle,stage_major_sap
import test_stage_major_engine as old
from shared_pipeline import stage_major_engine as e
CONTRACT=P(__file__).resolve().parents[3]/"docs/architecture/v020/song-assets"
class TestStageMajorSAP(unittest.TestCase):
    def test_actual_cpu_payloads_through_existing_serving_and_sap(self):
        with tempfile.TemporaryDirectory() as td:
            root=P(td);R=44100;t=np.arange(3*R)/R;src=root/"source.wav";y=.1*np.sin(2*np.pi*440*t)
            sf.write(src,np.column_stack([y,y]),R,subtype="PCM_16")
            a=unified.open_db(root/"original.sqlite");b=unified.open_db(root/"serving.sqlite")
            x=types.SimpleNamespace(mode="cpu",root=root,date=None,profile=unified.lp.load(P(unified.__file__).parent/"profiles/en.json"),knowledge=None,asr=[])
            cfg={"cpu_packages":{"fixture":"actual"},"ffmpeg":"actual"}
            try:
                with patch("unified.guard"):h=unified.track(a,"fixture",src,root,x,cfg)
                payloads={("synthetic-a",n):json.loads(p) for n,p in a.execute("select name,payload from stage")}
                fx=old.Fixture(root/"arm",payloads,source=src);run=e.Run(fx.report,fx.write_report(),fx.config,fx.csha)
                assets=lifecycle.TrackAssets(src,h,"synthetic",CONTRACT,"1"*40,sap.file_sha(P(unified.__file__).parent/"SHA256SUMS"),root/"asset-work",profile="analysis")
                with tempfile.TemporaryDirectory(dir=root) as wd,patch("unified.guard"):
                    out=stage_major_sap.consume(run,b,"fixture",src,P(wd),x,cfg,assets,dest=root/"published")
                self.assertIsNone(out["producer_error"])
                self.assertEqual(sap.verify(out["package"]),out["package"].name)
                for table in ("stage","stage_binding","stage_origin","source","source_origin"):
                    self.assertEqual(a.execute("select * from "+table+" order by 1,2").fetchall(),b.execute("select * from "+table+" order by 1,2").fetchall())
                self.assertEqual(b.execute("select count(*) from engine_provenance").fetchone()[0],1)
                origin=sap.read_json(out["package"]/"quality.json")["stage_major_origin"]
                self.assertEqual(origin["original_report_sha256"],run.report_sha256)
                self.assertFalse(origin["new_gpu_inference"])
                self.assertEqual(b.execute("select count(*) from sap_build").fetchone()[0],1)
                self.assertEqual(b.execute("select count(*) from completion").fetchone()[0],0)
            finally:a.close();b.close()
