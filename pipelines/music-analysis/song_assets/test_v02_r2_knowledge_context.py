import unittest
from v02_r2_knowledge_context import pilot_context,sha
from v02_r2_knowledge_context import select,canonical,DIMENSIONS,MAX_BYTES

class Context(unittest.TestCase):
    def make(self,states=None,language=None,**kw):
        return select(source_sha256="a"*64,evidence_sha256="b"*64,evidence_states=states or {},language=language,**kw)
    def test_empty(self):
        c=self.make();self.assertEqual(set(c["dimensions"]),set(DIMENSIONS))
        self.assertFalse(c["claims"]);self.assertFalse(c["dispatch_authorized"])
        self.assertTrue(all(x["state"]=="NO_ELIGIBLE_EVIDENCE" for x in c["dimensions"].values()))
    def test_conditional_harmony(self):
        c=self.make({"chords":"CANDIDATE"})
        self.assertEqual(c["dimensions"]["harmony"]["state"],"ADVISORY")
        self.assertEqual(c["dimensions"]["lyrics"]["state"],"NO_ELIGIBLE_EVIDENCE")
        for x in c["claims"].values():
            self.assertEqual(x["state"],"INSUFFICIENT_EVIDENCE")
            self.assertTrue(set(x["requires"])<=set(c["claims"]))
            self.assertTrue(x["sources"])
    def test_language(self):
        a=self.make({"lyric_alignment":"CANDIDATE"},"my",tradition="MYANMAR_TRADITION_VERIFIED")
        unknown=self.make({"lyric_alignment":"CANDIDATE"},"my")
        self.assertNotIn("K13-CL-LA13@1",unknown["claims"])
        self.assertIn({"root":"K13-CL-LA13@1","reason":"TRADITION_UNKNOWN"},unknown["dimensions"]["lyric_melody"]["deferred"])
        b=self.make({"lyric_alignment":"CANDIDATE"},"en")
        c=self.make({"lyric_alignment":"CANDIDATE"})
        self.assertIn("K13-CL-LA13@1",a["claims"])
        self.assertNotIn("K13-CL-LA13@1",b["claims"])
        self.assertNotIn("K13-CL-LA13@1",c["claims"])
    def test_abstain(self):
        self.assertEqual(self.make({"chords":"ABSTAIN"})["dimensions"]["harmony"]["state"],"NO_ELIGIBLE_EVIDENCE")
    def test_determinism_and_budget(self):
        s={"notes":"CANDIDATE","chords":"CANDIDATE","beats":"CANDIDATE","stems":"TECHNICAL_ESTIMATES_ONLY","clock":"MEASURED","relations":"CANDIDATE","acoustics":"MEASURED"}
        c=self.make(s);self.assertEqual(c,self.make(s))
        self.assertLessEqual(len(canonical(c)),MAX_BYTES)
        self.assertTrue(any(x["deferred"] for x in c["dimensions"].values()))
        self.assertEqual(c["dimensions"]["production"]["state"],"ADVISORY")
        self.assertEqual(c["acceptedClaims"],0)
    def test_wrong_input(self):
        for states,lang in (({"lyrics":"VERIFIED"},"my"),({"wrong":"MEASURED"},"my"),({},"xx")):
            with self.assertRaises(ValueError):self.make(states,lang)
    def test_budget(self):
        with self.assertRaises(ValueError):self.make(max_bytes=10)
    def test_supplement_binding(self):
        ident={"source_sha256":"a"*64,"native_clock":{"frame_count":100},"pilot_id":"test"}
        e=canonical({"identity":ident,"summary":{}})
        m=canonical({"files":[{"name":"01_EVIDENCE.json","sha256":sha(e),"bytes":len(e)}],"pilot":ident,"source_match":{"local_sha256":"a"*64},"acceptedClaims":0})
        a={"format":"audio-kg-pilot-measured-acoustics/1","source_sha256":"a"*64,"clock":ident["native_clock"],"pcm_sha256":"b"*64}
        a.update({k:0.0 for k in ("integrated_lufs","true_peak_dbtp","sample_peak_dbfs","lra_lu","crest_db","rms_dbfs")})
        raw=canonical(a)
        r={"format":"audio-kg-pilot01-local-evaluation/1","pilot_id":"test","acceptedClaims":0,"canonical_sap_modified":False,"independent_accuracy":"NOT_ASSESSED","files":{"06_MEASURED_ACOUSTICS.json":sha(raw)},"measurements":a}
        receipt=canonical(r)
        kw=dict(expected_manifest_sha256=sha(m),acoustics_raw=raw,acoustics_receipt_raw=receipt,expected_acoustics_receipt_sha256=sha(receipt))
        c=pilot_context(e,m,**kw)
        self.assertEqual(c["dimensions"]["production"]["state"],"ADVISORY")
        self.assertEqual(c["supplement_pins"]["acoustics_sha256"],sha(raw))
        with self.assertRaisesRegex(ValueError,"bytes drift"):
            pilot_context(e,m,**dict(kw,acoustics_raw=raw+b" "))
        with self.assertRaisesRegex(ValueError,"receipt drift"):
            pilot_context(e,m,**dict(kw,acoustics_receipt_raw=receipt+b" "))
        a["clock"]={"frame_count":99};wrong=canonical(a)
        r["files"]["06_MEASURED_ACOUSTICS.json"]=sha(wrong);r["measurements"]=a
        bad=canonical(r)
        with self.assertRaisesRegex(ValueError,"source/clock"):
            pilot_context(e,m,**dict(kw,acoustics_raw=wrong,acoustics_receipt_raw=bad,expected_acoustics_receipt_sha256=sha(bad)))
        with self.assertRaisesRegex(ValueError,"incomplete"):
            pilot_context(e,m,expected_manifest_sha256=sha(m),acoustics_raw=raw)
