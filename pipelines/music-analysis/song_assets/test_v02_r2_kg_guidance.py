import unittest
from v02_r2_kg_guidance import retrieve,ROOTS
class Guidance(unittest.TestCase):
 def test_dimensions(self):
    for d in ROOTS:
        x=retrieve(d);self.assertTrue(x["claims"]);self.assertFalse(x["dispatch_authorized"]);self.assertEqual(x["acceptedClaims"],0)
        ids={r["claim_ref"] for r in x["claims"]}
        for r in x["claims"]:
            self.assertLessEqual(set(r["requires"]),ids);self.assertEqual(r["state"],"INSUFFICIENT_EVIDENCE")
            self.assertTrue(r["condition"]);self.assertTrue(r["source_refs"])
            for c in r["cases"]:self.assertEqual(c["evidence_kind"],"SYNTHETIC_EXPECTED_NOT_OBSERVED")
 def test_language(self):
    a=retrieve("lyric_melody","my");b=retrieve("lyric_melody","en");c=retrieve("lyric_melody")
    self.assertIn("K13-CL-LA03@1",{r["claim_ref"] for r in a["claims"]})
    for v in (b,c):self.assertNotIn("K13-CL-LA03@1",{r["claim_ref"] for r in v["claims"]})
 def test_whole_closure_budget(self):
    v=retrieve("vocal",max_claims=1);self.assertTrue(v["skipped"]);self.assertLessEqual(len(v["claims"]),1)
    self.assertEqual(retrieve("production",max_claims=1)["claims"][0]["claim_ref"],"K09-CL-MP16@1")
 def test_no_match(self):
    x=retrieve("lyric_melody","en",focus_roots=["K13-CL-LA03@1"])
    self.assertEqual(x["status"],"NO_APPLICABLE_GUIDANCE")
    self.assertFalse(x["claims"]);self.assertEqual(x["skipped"][0]["reason"],"LANGUAGE_OR_DEPENDENCY_NOT_APPLICABLE")
    y=retrieve("vocal",max_claims=1,focus_roots=["K05-CL-VS20@1"])
    self.assertEqual(y["status"],"NO_APPLICABLE_GUIDANCE");self.assertEqual(y["skipped"][0]["reason"],"BUDGET_WHOLE_CLOSURE")
    with self.assertRaises(ValueError):retrieve("production",focus_roots=["K13-CL-LA03@1"])
 def test_negative(self):
    for kwargs in ({"dimension":"made_up"},{"dimension":"lyrics","language":"xx"},{"dimension":"lyrics","max_claims":0},{"dimension":"lyrics","max_claims":True}):
        with self.assertRaises(ValueError):retrieve(**kwargs)
 def test_counterexample(self):
    v=retrieve("harmony");self.assertTrue(any(c["polarity"]=="NEGATIVE" for r in v["claims"] for c in r["cases"]))
