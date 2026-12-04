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
                q=sap.read_json(final/"quality.json")
                self.assertEqual(q["producer_terminal"]["status"],"FAILED")
                timing=q["runtime_measurements"]
                self.assertEqual(set(timing["stage_wall_ns"]),{"acoustic","harmony_structure","production","separation","arrangement","vocal_pitch"})
                self.assertTrue(all(n>0 for n in timing["stage_wall_ns"].values()))
                self.assertGreater(timing["retention_and_alignment_diagnostic_wall_ns"],0)
                self.assertGreater(timing["failed_stage_wall_ns"],0)
                self.assertEqual(timing["scope"],"NATIVE_WALL_CLOCK_NOT_GPU_KERNEL_TIME")
                self.assertEqual(set(sap.read_json(final/"evidence/stage-links.json")["stages"]),{"acoustic","harmony_structure","production","separation","arrangement","vocal_pitch"})
                i=sap.ro(final/"manifest.sqlite")
                try:
                    self.assertEqual(i.execute("select status from package").fetchone()[0],"PARTIAL")
                    self.assertEqual(i.execute("select status from component where key='stems'").fetchone()[0],"PARTIAL")
                    self.assertEqual(i.execute("select status from component where key='lyrics'").fetchone()[0],"FAILED")
                finally:i.close()
                self.assertEqual(db.execute("select count(*) from completion").fetchone()[0],0)
                self.assertEqual(db.execute("select count(*) from sap_build").fetchone()[0],1)
                calls.clear()
                def resume_worker(py,action,modelroot,src,dst,runroot,day,profile):
                    calls.append(action)
                    if action=="omni":
                        import json
                        dst.write_text(json.dumps({"status":"UNVERIFIED_SINGING_ASR_CANDIDATE","model":"omniASR_CTC_1B_v2","language":"UNCONDITIONED","target_language":"eng_Latn","time_kind":"input_chunk_only","segments":[{"start":0.0,"end":1.0,"text":"synthetic"}]}))
                    else:raise RuntimeError("controlled late Whisper failure")
                resume=lifecycle.TrackAssets(source,h,"synthetic",CONTRACT,"1"*40,sap.file_sha(P(unified.__file__).parent/"SHA256SUMS"),root/"resume-work",resume_package=final)
                with tempfile.TemporaryDirectory(dir=root) as wd,patch("unified.guard"),patch("unified.worker",side_effect=resume_worker):
                    resumed=lifecycle.run_track(db,"fixture",source,P(wd),x,cfg,resume,dest=root/"published")
                self.assertEqual(calls,["omni","whisper"])
                self.assertNotEqual(resumed["package"],final)
                self.assertEqual(sap.read_json(resumed["package"]/"quality.json")["producer_terminal"]["failed_stage"],"asr_whisper")
                self.assertEqual(sap.read_json(resumed["package"]/"quality.json")["producer_terminal"]["reused_separation_identity"],assets.ids["separation"])
                self.assertEqual(db.execute("select count(*) from sap_build").fetchone()[0],2)
                self.assertEqual(db.execute("select status from attempt where stage='separation'").fetchone()[0],"REUSED")
                self.assertFalse((resumed["package"]/"events/lyrics.jsonl").is_file())
                native=sap.read_json(resumed["package"]/"evidence/native-stem-observations.json")
                self.assertEqual(native["stages"]["asr_omni"]["payload"]["segments"][0]["text"],"synthetic")
                self.assertEqual(native["timebase"],"NATIVE_STEM_OR_DECODER_LOCAL_UNQUALIFIED")
                self.assertTrue(all(sap.file_sha(resumed["package"]/"audio"/(k+".wav"))==sap.file_sha(final/"audio"/(k+".wav")) for k in sap.TRACKS))
                calls.clear()
                changed=dict(cfg,ffmpeg="changed")
                reject=lifecycle.TrackAssets(source,h,"synthetic",CONTRACT,"1"*40,sap.file_sha(P(unified.__file__).parent/"SHA256SUMS"),root/"reject-work",resume_package=final)
                with tempfile.TemporaryDirectory(dir=root) as wd,patch("unified.guard"),patch("unified.worker",side_effect=resume_worker):
                    bad=lifecycle.run_track(db,"fixture",source,P(wd),x,changed,reject,dest=root/"published")
                self.assertEqual(calls,[])
                self.assertEqual(bad["producer_error"],"ValueError")
                self.assertEqual(sap.read_json(bad["package"]/"quality.json")["producer_terminal"]["failed_stage"],"separation")
            finally:db.close()
