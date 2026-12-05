import hashlib
import json
import pathlib
import tempfile
import unittest
import numpy as np
import soundfile as sf
import pipeline_v2_prepare as prep
import pipeline_v2_intent as p
import sap_v2_contract as c

class Prepare(unittest.TestCase):
    def test_actual_stereo_native_and_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            path=pathlib.Path(d)/"control.wav"
            rate=16000;t=np.arange(rate*2)/rate
            x=np.stack((.2*np.sin(2*np.pi*330*t),.1*np.sin(2*np.pi*440*t)),axis=1)
            sf.write(path,x,rate,subtype="PCM_16")
            h=hashlib.sha256(path.read_bytes()).hexdigest()
            source=p.source_identity(path,h,"synthetic-control",{})
            with self.assertRaisesRegex(ValueError,"prepare source authority"):
                prep.prepare(path,source,authorize=lambda _:False)
            raw,pcm=prep.prepare(path,source,authorize=lambda _:True)
            a=hashlib.sha256(raw).hexdigest()
            obj=prep.verify_pcm(raw,pcm,a,source)
            self.assertEqual(obj["clock"],dict(sample_rate_hz=rate,frame_count=2*rate,source_channels=2))
            self.assertEqual(pcm.shape,(32000,2))
            self.assertAlmostEqual(obj["quality"]["sample_peak_linear"],.2,places=3)
            expected,actual=sf.read(path,dtype="float32",always_2d=True)
            self.assertEqual(actual,rate)
            np.testing.assert_array_equal(pcm,expected)
            with self.assertRaisesRegex(ValueError,"preseal intent authority"):
                prep.preseal(raw,pcm,a,source,"1"*64,verify_intent=lambda *args:False)
            snapshot,mapping=prep.preseal(raw,pcm,a,source,"1"*64,verify_intent=lambda *args:True)
            snap=c.load_snapshot(snapshot)
            self.assertEqual(snap["audio"]["end_frame"],32000)
            self.assertEqual(snap["audio"]["mapping_sha256"],hashlib.sha256(mapping).hexdigest())
            self.assertEqual(snap["audio"]["sha256"],hashlib.sha256(pcm.tobytes()).hexdigest())
            self.assertEqual(set(snap["evidence"]),{"source-clock","decoded-quality"})
            self.assertIn("lyrics",snap["unavailable"])
            changed=pcm.copy();changed[0,0]=.3
            with self.assertRaisesRegex(ValueError,"prepare PCM drift"):
                prep.verify_pcm(raw,changed,a,source)
            with self.assertRaisesRegex(ValueError,"prepare PCM geometry"):
                prep.verify_pcm(raw,pcm[:-1],a,source)
            z=json.loads(raw);z["quality"]["frame_count"]-=1;bad=c.canonical(z)
            with self.assertRaisesRegex(ValueError,"prepare clock drift"):
                prep.verify_pcm(bad,pcm,hashlib.sha256(bad).hexdigest(),source)
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"source bytes"):
                prep.prepare(path,source,authorize=lambda _:True)

if __name__=="__main__":
    unittest.main()
