import tempfile,unittest,pathlib
import numpy as np
import soundfile as sf
import sap
from harmony_evidence import estimate,measure
class TestHarmonyEvidence(unittest.TestCase):
    def test_triad_silence_mono_and_source_binding(self):
        R=16000;t=np.arange(2*R)/R
        def tones(notes):
            return np.column_stack([sum(.05*np.sin(2*np.pi*440*2**((n-69)/12)*t) for n in notes)]*2).astype(np.float32)
        for notes,label,low,bass_label in [([60,64,67],"C:maj",48,"C"),([57,60,64],"A:min",45,"A")]:
            z=estimate(tones(notes),R,tones([low]),R)
            self.assertEqual(z["label"],label)
            self.assertEqual(z["bass_pitch_class_candidate"],bass_label)
        self.assertIsNone(estimate(tones([60]),R,tones([48]),R)["label"])
        self.assertIsNone(estimate(tones([]),R,tones([]),R)["label"])
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);arts=[]
            for k,x in [("other",tones([60,64,67])),("bass",tones([48]))]:
                p=root/(k+".wav");sf.write(p,x,R,subtype="FLOAT")
                arts.append({"id":k,"path":p.name,"sha256":sap.file_sha(p),"waveform":{"mapping":"ALIGNED_FULL","frame_count":len(t),"sample_rate_hz":R,"channels":2}})
            native=[{"id":"n","state":"CANDIDATE","start_frame":0,"end_frame":len(t),"value":{"label":"F:maj"}}]
            q=measure(root,arts,len(t),R,native)
            self.assertEqual(q["windows"][0]["relation"],"CONFLICT")
            self.assertEqual(q["summary"]["relation_frames"],{"CONFLICT":len(t)})
            self.assertEqual(q["windows"][0]["native_record_id"],"n")
            arts[0]["waveform"]["mapping"]="UNKNOWN"
            self.assertIsNone(measure(root,arts,len(t),R,native))
