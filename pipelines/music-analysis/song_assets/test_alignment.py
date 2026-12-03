import tempfile,pathlib,unittest,sys
import numpy as np
import soundfile as sf
P=pathlib.Path
sys.path.insert(0,str(P(__file__).resolve().parents[1]))
import sap,unified,alignment
from source_clock import NativeClock
class TestAlignment(unittest.TestCase):
    def test_broadband_exact_and_shifted_waveforms(self):
        with tempfile.TemporaryDirectory() as td:
            root=P(td);R=44100;N=R*3
            rng=np.random.default_rng(77)
            a=rng.normal(0,.025,(N,2)).astype("float32")
            src=root/"source.wav";sf.write(src,a,R,subtype="PCM_16")
            inp=root/"track.wav";unified.transcode(src,inp,R,2)
            x,_=sf.read(inp,dtype="float32",always_2d=True)
            clock=NativeClock(src,sap.file_sha(src));stems={}
            for k in sap.TRACKS:
                p=root/(k+".wav");sf.write(p,x/4,R,subtype="PCM_24");stems[k]=p
            good=alignment.diagnose(clock,src,inp,stems)
            self.assertTrue(good["input_pcm_equal"]);self.assertTrue(good["windows"])
            self.assertTrue(all(v["peak_lag_frames"]==0 and v["zero_lag_correlation"]>.99 for v in good["windows"]))
            self.assertEqual(good["qualification"],"UNQUALIFIED")
            for p in stems.values():sf.write(p,np.roll(x/4,37,axis=0),R,subtype="PCM_24")
            shifted=alignment.diagnose(clock,src,inp,stems)
            self.assertTrue(all(v["peak_lag_frames"]==37 for v in shifted["windows"]))
            self.assertEqual(shifted["qualification"],"UNQUALIFIED")
            sf.write(stems["vocals"],x[:-1]/4,R,subtype="PCM_24")
            self.assertEqual(alignment.diagnose(clock,src,inp,stems)["reason"],"GEOMETRY_MISMATCH")
