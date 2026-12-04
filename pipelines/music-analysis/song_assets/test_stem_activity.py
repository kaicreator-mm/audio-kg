import tempfile,unittest,pathlib
import numpy as np
import soundfile as sf
import sap
from stem_activity import measure

class TestStemActivity(unittest.TestCase):
    def test_multiscale_mapping_and_energy(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);R=44100;S=16000;N=12*R+R//2
            x=np.zeros((int(12.5*S),2),dtype=np.float32)
            # Opposite phase channels: mono mean is zero but energy is present.
            x[4*S:8*S,0]=.2;x[4*S:8*S,1]=-.2
            arts=[]
            for k in sorted(sap.TRACKS):
                p=root/(k+".wav");sf.write(p,x if k=="vocals" else np.zeros_like(x),S,subtype="FLOAT")
                arts.append({"id":k,"path":p.name,"sha256":sap.file_sha(p),"waveform":{"mapping":"ALIGNED_FULL","frame_count":len(x),"sample_rate_hz":S,"channels":2}})
            q=measure(root,arts,N,R)
            v=q["tracks"]["vocals"]
            self.assertEqual(len(v["one_second"]),13)
            self.assertEqual(len(v["four_second"]),4)
            self.assertEqual(v["one_second"][-1]["end_frame"],N)
            self.assertEqual(v["one_second"][-1]["sample_values"],S)
            self.assertAlmostEqual(v["four_second"][1]["rms"],.2,places=6)
            self.assertAlmostEqual(v["whole_rms"],.2*(4/12.5)**.5,places=6)
            self.assertEqual([(z["boundary_frame"],z["direction"]) for z in v["selected_changes"]],[(4*R,"RISE"),(8*R,"FALL")])
            self.assertEqual(q["tracks"]["bass"]["selected_changes"],[])
            self.assertEqual(q["boundary_candidates"],[])
            a=next(a for a in arts if a["id"]=="bass")
            p=root/a["path"];sf.write(p,x,S,subtype="FLOAT");a["sha256"]=sap.file_sha(p)
            q=measure(root,arts,N,R)
            self.assertEqual([(z["boundary_frame"],z["track_count"]) for z in q["boundary_candidates"]],[(4*R,2),(8*R,2)])
            self.assertTrue(all(z["state"]=="MULTITRACK_ENERGY_CHANGE_NOT_SECTION_TRUTH" for z in q["boundary_candidates"]))
            arts[0]["waveform"]["mapping"]="UNKNOWN"
            self.assertIsNone(measure(root,arts,N,R))
