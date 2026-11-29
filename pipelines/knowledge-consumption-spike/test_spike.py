import copy,json,pathlib,unittest
import compile_slice as cs, consumer as c
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.b=cs.compile_slice()
    def test_exact_slice(self):
        self.assertEqual(len(self.b["claims"]),44)
        self.assertEqual(sum(len(x["views"]) for x in self.b["claims"].values()),128)
        self.assertEqual(self.b["acceptedClaims"],0)
        for x in self.b["claims"].values():
            self.assertTrue(x["evidence"] and x["sources"])
            for v in x["sources"].values():
                self.assertTrue({"grade","version","uri","anchor","rights"}<=set(v))
                self.assertEqual(v["rights"],"UNKNOWN_NO_IMPORT")
            for v in x["views"].values():self.assertEqual(v["evidenceKind"],"SYNTHETIC_EXPECTED_NOT_OBSERVED")
    def test_generic_scope(self):
        for lang in ["zh","en","ja"]:
            r=c.discover(self.b,"lyric_pitch",{"language":lang})
            self.assertEqual(r["roots"]["K13-CL-LA13@1"],"OUT_OF_SCOPE")
            self.assertEqual(r["closure"]["K13-CL-LA03@1"],"OUT_OF_SCOPE")
            self.assertEqual(r["closure"]["K13-CL-LA02@1"],"OUT_OF_SCOPE")
            self.assertEqual(c.discover(self.b,"harmony",{"language":lang})["roots"]["K16-CL-MU22@1"],"OUT_OF_SCOPE")
    def test_my_unknown(self):
        r=c.discover(self.b,"lyric_pitch",{"language":"my"})
        self.assertEqual(r["roots"]["K13-CL-LA13@1"],"INSUFFICIENT_EVIDENCE")
    def test_my_contradiction(self):
        # Single current singing mode cannot establish a speech-specific dependency.
        r=c.discover(self.b,"lyric_pitch",{"language":"my","verified_vocal_mode":"singing","verified_tradition":"my_historical_traditional"})
        self.assertEqual(r["roots"]["K13-CL-LA13@1"],"OUT_OF_SCOPE")
    def test_no_culture_from_language(self):
        self.assertEqual(c.discover(self.b,"harmony",{"language":"my","culture":"my_historical_traditional"})["roots"]["K16-CL-MU22@1"],"INSUFFICIENT_EVIDENCE")
    def test_unknown_language(self):
        self.assertEqual(c.plan(self.b,"pitch",{},["separation"],["yin_f0"])["route"],"NEED_SCOPE")
    def test_dangling_cycle(self):
        for target in ("missing","K07-CL-AC05@1"):
            b=copy.deepcopy(self.b);b["claims"]["K07-CL-AC05@1"]["requires"].append({"from":"K07-CL-AC05@1","type":"requires","to":target})
            with self.assertRaises(ValueError):c.discover(b,"pitch",{"language":"my"})
    def test_method_paths(self):
        for lang in ("my","zh","en","ja"):
            for task,(_,tool,pre,ref) in c.METHODS.items():
                f={"language":lang}
                r=c.plan(self.b,task,f,[],[tool])
                self.assertEqual(r["route"],"NEED_PREREQUISITES")
                self.assertEqual(c.plan(self.b,task,f,pre,[])["route"],"NEED_TOOL")
                r=c.plan(self.b,task,f,pre,[tool],[ref])
                self.assertEqual(r["route"],"PROPOSE_CANDIDATE_MEASUREMENT")
                self.assertFalse(r["reference_verified"]);self.assertFalse(r["execution_authorized"]);self.assertEqual(r["acceptedClaims"],0)
                stage=c.METHODS[task][0]
                self.assertEqual(c.plan(self.b,task,f,[*pre,stage],[tool])["route"],"REVIEW_EXISTING_CANDIDATE")
    def test_unknown_task(self):
        with self.assertRaises(ValueError):c.plan(self.b,"delete_files",{"language":"my"},[],["shell"])
    def test_unsupported_tool(self):
        self.assertEqual(c.plan(self.b,"pitch",{"language":"my"},["separation"],["shell"])["route"],"NEED_TOOL")
if __name__=="__main__":unittest.main()
