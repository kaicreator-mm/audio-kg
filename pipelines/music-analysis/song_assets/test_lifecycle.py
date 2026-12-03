"""Real native CPU algorithms + controlled separation worker and late failure.
No actual GPU inference, no real-song acquisition."""
import pathlib,tempfile,unittest,sys,types
from unittest.mock import patch
import numpy as np
import soundfile as sf
P=pathlib.Path
sys.path.insert(0,str(P(__file__).resolve().parents[1]))
import sap,projection,unified,lifecycle
CONTRACT=P(__file__).resolve().parents[3]/"docs/architecture/v020/song-assets"
class TestLifecycle(unittest.TestCase):
    def test_partial_after_separation_and_asr_failure(self):
        with tempfile.TemporaryDirectory() as td:
            root=P(td);R=44100;t=np.arange(3*R)/R
            source=root/"source.wav";sf.write(source,.2*np.sin(2*np.pi*440*t),R)
            h=sap.file_sha(source);db=unified.open_db(root/"ledger.sqlite")
            profile=unified.lp.load(P(unified.__file__).parent/"profiles/en.json")
            x=types.SimpleNamespace(mode="gpu",root=root,date=None,profile=profile,knowledge=None,gpu_root=root,omni_root=root,asr=["omni","whisper"])
            cfg={"cpu_packages":{"fixture":"actual CPU"},"ffmpeg":"actual","models":{"demucs_whisper_receipt":"a","omni_receipt":"b"}}
            assets=lifecycle.TrackAssets(source,h,"synthetic",CONTRACT,"1"*40,sap.file_sha(P(unified.__file__).parent/"SHA256SUMS"),root/"asset-work")
            calls=[]
            def worker(py,action,modelroot,src,dst,runroot,day,profile):
                calls.append(action)
                if action=="separate":
                    out=dst/"955717e8"/"track";out.mkdir(parents=True)
                    for k in sap.TRACKS:sf.write(out/(k+".wav"),.04*np.sin(2*np.pi*440*t),R,subtype="PCM_24")
                else:raise RuntimeError("controlled late ASR failure")
            try:
                with tempfile.TemporaryDirectory(dir=root) as wd,patch("unified.guard"),patch("unified.worker",side_effect=worker):
                    out=lifecycle.run_track(db,"fixture",source,P(wd),x,cfg,assets,dest=root/"published")
                self.assertEqual(calls,["separate","omni"])
                self.assertEqual(out["producer_error"],"RuntimeError")
                final=out["package"];self.assertEqual(sap.verify(final),final.name)
                self.assertFalse((root/"asset-work"/"retained").exists())
                self.assertEqual(set(p.name for p in (final/"audio").iterdir()),{k+".wav" for k in sap.TRACKS})
                self.assertEqual(sap.read_json(final/"quality.json")["producer_terminal"]["status"],"FAILED")
                self.assertEqual(set(sap.read_json(final/"evidence/stage-links.json")["stages"]),{"acoustic","harmony_structure","production","separation","arrangement","vocal_pitch"})
                i=sap.ro(final/"manifest.sqlite")
                try:
                    self.assertEqual(i.execute("select status from package").fetchone()[0],"PARTIAL")
                    self.assertEqual(i.execute("select status from component where key='stems'").fetchone()[0],"PARTIAL")
                    self.assertEqual(i.execute("select status from component where key='lyrics'").fetchone()[0],"NOT_RUN")
                finally:i.close()
                self.assertEqual(db.execute("select count(*) from completion").fetchone()[0],0)
                self.assertEqual(db.execute("select count(*) from sap_build").fetchone()[0],1)
            finally:db.close()
