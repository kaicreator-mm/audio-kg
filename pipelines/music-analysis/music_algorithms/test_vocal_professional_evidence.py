import unittest
import numpy as np
from .vocal_professional_evidence import build,digest,canonical
from .vocal_swift_f0 import MODEL_SHA256
class Fake:
    def infer(self,x):
        r=[(t,220.) for t in range(0,len(x),256)]
        return {"rows":r,"confidence":[.9]*len(r),"raw_pitch_hz":[220.]*len(r),"sample_rate":16000,"model_sha256":MODEL_SHA256}
class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.x=(.25*np.sin(2*np.pi*220*np.arange(16000)/16000)).astype("<f4")
        self.b={"clip_id":"synthetic","role":"solo_dev","source_sha256":"a"*64,"role_sha256":"b"*64,"pcm_sha256":digest(self.x.tobytes())}
    def test_deterministic(self):
        a=build(self.x,self.b,Fake(),fixture=True);b=build(self.x,self.b,Fake(),fixture=True)
        self.assertEqual(canonical(a),canonical(b))
        self.assertEqual(sum(q["frames"] for q in a["regions"]),a["pitch"]["voiced_frames"])
        self.assertEqual(a["unknown"]["hsmm"],"NOT_RUN_NO_SEQUENCE_AND_EMISSIONS")
    def test_clock(self):
        b=dict(self.b,native_support={"start":44100,"end_exclusive":88200,"rate":44100})
        self.assertEqual(build(self.x,b,Fake(),fixture=True)["clock"]["native_rate"],44100)
        b["native_support"]["end_exclusive"]+=100
        with self.assertRaises(ValueError):build(self.x,b,Fake(),fixture=True)
    def test_digest(self):
        with self.assertRaises(ValueError):build(self.x,dict(self.b,pcm_sha256="c"*64),Fake(),fixture=True)
    def test_unknown(self):
        a=build(self.x,self.b,Fake(),fixture=True);self.assertEqual(a["clock"]["state"],"RELATIVE_ONLY")
        self.assertEqual(a["unknown"]["identity"],"NOT_ASSESSED")
    def test_invalid_detector(self):
        class Bad(Fake):
            def infer(self,x):return dict(super().infer(x),model_sha256="c"*64)
        with self.assertRaises(ValueError):build(self.x,self.b,Bad(),fixture=True)
    def test_envelope_support(self):
        a=build(self.x,self.b,Fake(),fixture=True)
        for q in a["regions"]:
            e=q["envelope"]
            if e["state"]=="MEASURED":
                self.assertGreaterEqual(e["center_sample"]-1024,q["start_center"])
                self.assertLessEqual(e["center_sample"]+1023,q["last_center"])

    def test_fixture_fail_closed(self):
        with self.assertRaises(ValueError):build(self.x,self.b,Fake())
        self.assertEqual(build(self.x,self.b,Fake(),fixture=True)["pitch"]["inference"],"FIXTURE_NOT_MODEL_INFERENCE")
