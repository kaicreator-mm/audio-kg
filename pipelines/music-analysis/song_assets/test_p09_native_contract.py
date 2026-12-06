"""Focused P09 native contract regressions; actual local process failure."""
import copy,json,pathlib,sys,tempfile,unittest,wave,struct,hashlib
import numpy as np
import sap_v2_contract as c
import pipeline_v2_mix_features as mix
import pipeline_v2_trial_failure as failure
import pipeline_v2_local_process as process
import p09_native_mix as native
from source_clock import NativeClock
P=pathlib.Path

class Native(unittest.TestCase):
    def test_fixed_gate(self):
        clock=dict(sample_rate_hz=22050,frame_count=220500,source_channels=1)
        beats=list(range(0,220500,11025))
        peaks=[dict(bpm=120,autocorrelation=.9)]
        a=mix.route_choice(clock,beats,peaks)
        self.assertEqual(a["route"],"BEAT_SYNC_CQT")
        z=mix.route_choice(clock,beats,peaks,"FIXED_CQT_CANDIDATE")
        self.assertEqual(z["route"],"FIXED_CQT_CANDIDATE")
        self.assertEqual(z["reason"],"FIXED_ONLY_ADMISSION")
        self.assertEqual(z["windows"],[[i,i+44100] for i in range(0,220500,44100)])
        with self.assertRaisesRegex(ValueError,"route admission"):mix.route_choice(clock,beats,peaks,"BEAT_SYNC_CQT")
    def test_native_restore(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d)/"tone.wav"
            with wave.open(str(p),"wb") as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
                w.writeframes(np.arange(16000,dtype="<i2").tobytes())
            h=hashlib.sha256(p.read_bytes()).hexdigest()
            original=NativeClock(p,h,keep_pcm=True)
            got=NativeClock.restore(p,original.receipt,original.pcm,authorize=lambda r:r==original.receipt)
            self.assertEqual(got.receipt,original.receipt)
            self.assertTrue(np.array_equal(got.pcm,original.pcm))
            with self.assertRaisesRegex(ValueError,"receipt authority"):NativeClock.restore(p,original.receipt,original.pcm,authorize=lambda r:False)
            changed=original.pcm.copy();changed[0,0]=.5
            with self.assertRaisesRegex(ValueError,"PCM bytes"):NativeClock.restore(p,original.receipt,changed,authorize=lambda r:True)
    def test_same_length_prior_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d)/("a"*64+".f32le");p.write_bytes(b"1234")
            before=native.scratch_inventory(d);p.write_bytes(b"4321")
            with self.assertRaisesRegex(ValueError,"prior PCM changed"):native.retained_bytes(before,native.scratch_inventory(d))
    def test_actual_failed_process_retained_bytes(self):
        import os
        with tempfile.TemporaryDirectory() as d:
            p=P(d)/("b"*64+".f32le");p.write_bytes(b"prior")
            before=native.scratch_inventory(d)
            code="from pathlib import Path; Path('.pcm-interrupted').write_bytes(b'x'*8192); raise SystemExit(7)"
            o=process.run_json([sys.executable,"-c",code],cwd=d,env=dict(os.environ,CUDA_VISIBLE_DEVICES=""),limits=process.Limits(5,256*1024**2,4096,65536))
            self.assertEqual(o["status"],"NONZERO_EXIT")
            self.assertEqual(failure.observation(o)["output_bytes"],0)
            o["retained_new_pcm_bytes"]=native.retained_bytes(before,native.scratch_inventory(d))
            self.assertEqual(failure.ProcessFailure(o).outcome,o)
            self.assertEqual(failure.observation(o)["output_bytes"],8192)
            r=c.canonical(dict(identity_sha256="a"*64,arm_sha256="b"*64,child_sha256="c"*64,recipe_sha256="d"*64))
            ev=json.loads(failure.evidence(r,o))
            self.assertEqual(ev["format"],"audio-kg-local-failure-evidence/2")
            self.assertEqual(ev["observed"]["output_bytes"],8192)
            bad=dict(o,retained_new_pcm_bytes=-1)
            with self.assertRaisesRegex(ValueError,"retained bytes"):failure.observation(bad)
if __name__=="__main__":unittest.main()
