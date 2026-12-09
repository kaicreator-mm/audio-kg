import unittest,copy
from v02_r3_vocal_overlay import *
def fixture():
    h="a"*64;clock={"kind":"DECODED_SOURCE_FRAME","interval_semantics":"HALF_OPEN","sample_rate_hz":48000,"frame_count":480000,"source_channels":2}
    f={k:b"{}" for k in PARENT_FILES};f["09_EVIDENCE_PACK_INDEX.json"]=canonical({"source_sha256":h,"clock":clock})
    a={"clock":clock,"source_sha256":h,"pack_index_sha256":sha(f["09_EVIDENCE_PACK_INDEX.json"]),"inventory_sha256":sha(f["11_EVIDENCE_INVENTORY.json"])}
    p=canonical({"format":"audio-kg-r2-drive-exchange-candidate/1","source_sha256":h,"anchor":a,"request_sha256":sha(canonical(a)),"files":pins(f),"acceptedClaims":0,"dispatch_authorized":False,"canonical_import":False})
    cards={"x":{"support_centers":[0,256],"role":"estimated_vocals","value":220.}}
    a={"source_sha256":h,"clip_id":"c","dispatch_authorized":False,"roles":[{"role":"estimated_vocals"},{"role":"estimated_residual"}],"native_support":{"native_start":48000,"native_end_exclusive":96000,"native_rate":48000,"witness":{"source_frames":480000}},"inventory_sha256":sha(canonical(cards))}
    s={"anchor":a,"request_sha256":sha(canonical(a)),"cards":cards,"prompt":"fixture"}
    return p,f,s
class OverlayTests(unittest.TestCase):
    def setUp(self):self.p,self.f,self.s=fixture()
    def compile(self):return compile_overlay(self.p,self.f,[self.s],expected_parent_sha256=sha(self.p),expected_sidecar_batch_sha256="b"*64)
    def test_compile(self):self.assertEqual(self.compile(),self.compile())
    def test_parent_bytes(self):
        self.f["12_PROMPT.txt"]=b"changed"
        with self.assertRaises(ValueError):self.compile()
    def test_source(self):
        self.s["anchor"]["source_sha256"]="c"*64;self.s["request_sha256"]=sha(canonical(self.s["anchor"]))
        with self.assertRaises(ValueError):self.compile()
    def test_outside(self):
        self.s["anchor"]["native_support"]["native_end_exclusive"]=48001;self.s["request_sha256"]=sha(canonical(self.s["anchor"]))
        with self.assertRaises(ValueError):self.compile()
    def test_condition(self):
        for rows,want in (([{"id":"a","start":48000,"end":48769}],"CONTAINED"),([{"id":"a","start":48000,"end":48768}],"PARTIAL"),([{"id":"a","start":48769,"end":49000}],"NO_OVERLAP_UNKNOWN"),([{"id":"a","start":48000,"end":49000},{"id":"b","start":48001,"end":49001}],"AMBIGUOUS")):
            z=condition(self.s,rows,kind="EXPLICIT_PHONEME_INTERVAL_CANDIDATE",provenance_sha256="d"*64)
            self.assertEqual(z["rows"]["x"]["state"],want)
    def test_return(self):
        o=self.compile();r={"format":"audio-kg-r3-vocal-sidecar-return/1","request_sha256":self.s["request_sha256"],"claims":[{"ref":"x","role":"estimated_vocals","value":220.,"support_centers":[0,256]}],"feedback":[],"abstentions":[],"acceptedClaims":0}
        z={"format":RESPONSE,"request_sha256":o["request_sha256"],"returns":{"c":r},"acceptedClaims":0}
        def check():
            b=canonical(z);return inspect_extension(b,o,{"c":self.s},expected_overlay_sha256=o["request_sha256"],expected_response_sha256=sha(b))
        self.assertEqual(check()["clip_inspections"]["c"]["checked_measurements"],1)
        z["returns"]["c"]["claims"][0]["value"]=330.
        with self.assertRaises(ValueError):check()
    def test_missing_return(self):
        o=self.compile();b=canonical({"format":RESPONSE,"request_sha256":o["request_sha256"],"returns":{},"acceptedClaims":0})
        with self.assertRaises(ValueError):inspect_extension(b,o,{"c":self.s},expected_overlay_sha256=o["request_sha256"],expected_response_sha256=sha(b))
