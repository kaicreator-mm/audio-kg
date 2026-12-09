import unittest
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
        self.assertEqual(c["acceptedClaims"],0)
    def test_wrong_input(self):
        for states,lang in (({"lyrics":"VERIFIED"},"my"),({"wrong":"MEASURED"},"my"),({},"xx")):
            with self.assertRaises(ValueError):self.make(states,lang)
    def test_budget(self):
        with self.assertRaises(ValueError):self.make(max_bytes=10)
