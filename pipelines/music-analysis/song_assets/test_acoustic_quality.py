import pathlib,tempfile,unittest,shutil
import numpy as np
import soundfile as sf
import sap
from source_clock import NativeClock
class TestAcousticQuality(unittest.TestCase):
    def test_native_pcm_and_unchanged_clock_receipt(self):
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td)/"source.wav";sr=16000
            t=np.arange(sr*3)/sr
            x=np.zeros((sr*4,2),dtype=np.float32)
            x[sr:,0]=.3*np.sin(2*np.pi*440*t);x[sr:,1]=x[sr:,0]
            sf.write(p,x,sr,subtype="FLOAT")
            a=NativeClock(p,sap.file_sha(p))
            b=NativeClock(p,sap.file_sha(p),measure_quality=True)
            self.assertEqual(a.receipt,b.receipt)
            q=b.acoustic_quality
            self.assertEqual(q["status"],"MEASURED")
            self.assertEqual(q["leading_quiet_end_frame"],sr)
            self.assertAlmostEqual(q["stereo_correlation"],1)
            self.assertAlmostEqual(q["side_mid_rms_ratio"],0)
            self.assertEqual(q["samples_above_full_scale"],0)
            self.assertIsNone(b.pcm)
            self.assertEqual(q["acceptedClaims"],0)
    def test_over_scale_and_mono(self):
        from acoustic_quality import measure
        x=np.array([[1.5],[-1.5],[0]],dtype="<f4")
        q=measure(x,16000,pathlib.Path(shutil.which("ffmpeg")))
        self.assertEqual(q["samples_above_full_scale"],2)
        self.assertIsNone(q["stereo_correlation"])
        self.assertIn("DECODED_FLOAT_ABOVE_FULL_SCALE",q["flags"])

    def test_periodicity_candidates_not_forced_on_silence(self):
        from tempo_periodicity import candidates
        rate=16000
        x=np.zeros((rate*12,1),dtype=np.float32)
        self.assertEqual(candidates(x,rate),[])
        pulse=np.hanning(160).astype(np.float32)
        for start in range(0,len(x)-160,round(rate*60/140)):
            x[start:start+160,0]=pulse
        self.assertTrue(any(abs(z["bpm"]-140)<3 for z in candidates(x,rate)))
