import copy,json,pathlib,tempfile,unittest
from .compile_overlay import compile,MY
from .discovery import discover, METHODS
ROOT=pathlib.Path(__file__).resolve().parents[3]
class Spike(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.d=compile(ROOT)
    def test_counts(self):
        self.assertEqual(len(self.d["claims"]),44)
        self.assertEqual(sum(len(c["cases"]) for c in self.d["claims"].values()),128)
        self.assertEqual(len(self.d["packids"]),19)
    def test_determinism(self):self.assertEqual(self.d,compile(ROOT))
    def test_cross_language(self):
        for lang in ("zh","en","ja"):
            for task in ("association","harmony_structure"):
                r=discover(self.d,task,lang)
                self.assertFalse(MY&set(r["review_refs"]))
                self.assertIn("K13-CL-LA13@1" if task=="association" else "K16-CL-MU22@1",r["rejected_roots"])
    def test_burmese_missing_reference(self):
        r=discover(self.d,"association","my")
        self.assertIn("K13-CL-LA02@1",r["review_refs"])
        self.assertEqual(r["claim_states"]["K13-CL-LA13@1"],"INSUFFICIENT_EVIDENCE")
        self.assertFalse(r["dispatch_authorized"]);self.assertEqual(r["acceptedClaims"],0)
    def test_culture_exclusion(self):
        r=discover(self.d,"association","my","OTHER_VERIFIED")
        self.assertEqual(r["claim_states"]["K13-CL-LA13@1"],"NOT_APPLICABLE")
    def test_cycle(self):
        d=copy.deepcopy(self.d);d["claims"]["K13-CL-LA02@1"]["requires"]=["K13-CL-LA13@1"]
        with self.assertRaisesRegex(ValueError,"cycle"):discover(d,"association","my")
    def test_dangling(self):
        d=copy.deepcopy(self.d);d["claims"]["K13-CL-LA13@1"]["requires"]=["missing"]
        with self.assertRaisesRegex(ValueError,"dangling"):discover(d,"association","en")
    def test_source_metadata(self):
        for c in self.d["claims"].values():
            for s in c["sources"].values():
                self.assertTrue({"grade","uri","version","anchor","rights","locator"}<=set(s))
                self.assertEqual(s["rights"],"UNKNOWN_NO_IMPORT")
            for v in c["cases"]:self.assertEqual(v["view"]["evidenceKind"],"SYNTHETIC_EXPECTED_NOT_OBSERVED")
    def test_no_self_attested_evidence(self):
        with self.assertRaises(TypeError):discover(self.d,"asr","my",evidence={"verified":True})
    def test_unknown_task_language(self):
        for t,l in (("invented","my"),("asr","xx")):
            with self.assertRaises(ValueError):discover(self.d,t,l)
    def test_methods_differ(self):
        a=discover(self.d,"asr","en");b=discover(self.d,"vocal_pitch","en")
        self.assertNotEqual(a["method_candidate"],b["method_candidate"])
        self.assertNotEqual(a["missing_evidence"],b["missing_evidence"])
    def test_all_task_language_matrix(self):
        for language in ("my","zh","en","ja"):
            for task in METHODS:
                r=discover(self.d,task,language)
                self.assertTrue(r["review_refs"])
                self.assertTrue(r["missing_evidence"])
                self.assertFalse(r["dispatch_authorized"])
                self.assertEqual(r["acceptedClaims"],0)
                if language!="my":self.assertFalse(MY&set(r["review_refs"]))
    def test_pack_drift(self):
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d)
            for rel in ("knowledge","queries","pipelines"):
                (d/rel).mkdir()
            (d/"queries/integration").symlink_to(ROOT/"queries/integration",target_is_directory=True)
            (d/"pipelines/music-analysis").symlink_to(ROOT/"pipelines/music-analysis",target_is_directory=True)
            for i in range(1,20):
                k=f"K{i:02}"
                if i!=1:(d/"knowledge"/k).symlink_to(ROOT/"knowledge"/k,target_is_directory=True)
                else:
                    t=d/"knowledge"/k;t.mkdir()
                    (t/"qualification.json").symlink_to(ROOT/"knowledge"/k/"qualification.json")
                    (t/"candidate.json").write_bytes((ROOT/"knowledge"/k/"candidate.json").read_bytes()+b" ")
            with self.assertRaisesRegex(ValueError,"pack drift"):compile(d)
if __name__=="__main__":unittest.main()
