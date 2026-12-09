import unittest,copy
from v02_r3_vocal_sidecar import *
def fixture():
    h="a"*64;p="b"*24
    return {"format":"audio-kg-professional-vocal-evidence/1","claim_scope":"DESCRIPTIVE_CANDIDATE_EVIDENCE_ONLY","id":p,"source":{"source_sha256":h,"clip_id":"fixture","role":"solo_dev","role_sha256":h,"pcm_sha256":h},"clock":{"state":"NATIVE_SUPPORT_BOUND","rate":16000,"length_samples":16000,"native_start":0,"native_end_exclusive":16000,"native_rate":16000},"pitch":{"inference":"PINNED_SWIFTF0","voiced_frames":1},"regions":[{"id":p+":region:0","start_center":256,"last_center":256,"frames":1,"median_pitch_hz":220.,"modulation_windows":[],"envelope":{"state":"UNAVAILABLE"}}],"boundaries":[],"onset_evidence":[]}
class SidecarTests(unittest.TestCase):
    def setUp(self):
        self.x=fixture();self.r=compile_clip([self.x],batch_sha256="c"*64);k=next(iter(self.r["cards"]));c=self.r["cards"][k]
        self.z={"format":RESPONSE,"request_sha256":self.r["request_sha256"],"claims":[{"ref":k,**{a:c[a] for a in ("value","role","support_centers")}}],"feedback":[],"abstentions":[],"acceptedClaims":0}
    def check(self,z):
        b=canonical(z);return inspect(b,self.r,expected_request_sha256=self.r["request_sha256"],expected_response_sha256=sha(b))
    def test_roundtrip(self):self.assertEqual(self.check(self.z)["checked_measurements"],1)
    def test_deterministic(self):self.assertEqual(self.r,compile_clip([self.x],batch_sha256="c"*64))
    def test_misquote(self):
        for k,v in (("value",221.),("role","estimated_vocals"),("support_centers",[0,256]),("ref","other")):
            z=copy.deepcopy(self.z);z["claims"][0][k]=v
            with self.assertRaises(ValueError):self.check(z)
    def test_duplicate(self):
        self.z["claims"]*=2
        with self.assertRaises(ValueError):self.check(self.z)
    def test_request_pin(self):
        self.z["request_sha256"]="f"*64
        with self.assertRaises(ValueError):self.check(self.z)
    def test_fixture_scope(self):
        self.x["claim_scope"]="SYNTHETIC_FIXTURE_ONLY"
        with self.assertRaises(ValueError):compile_clip([self.x],batch_sha256="c"*64)
    def test_feedback(self):
        self.z["feedback"]=[{"target":"pitch","refs":[self.z["claims"][0]["ref"]],"proposal":"candidate","test":"independent test"}]
        self.assertEqual(self.check(self.z)["feedback_candidates"],1)
        self.z["feedback"][0]["target"]="unknown"
        with self.assertRaises(ValueError):self.check(self.z)
    def test_json_strict(self):
        for b in (b'{"x":1,"x":2}',b'{"x":NaN}'):
            with self.assertRaises(ValueError):parse(b,100)
    def test_missing_role(self):
        self.x["source"]["role"]="estimated_vocals"
        with self.assertRaises(ValueError):compile_clip([self.x],batch_sha256="c"*64)
