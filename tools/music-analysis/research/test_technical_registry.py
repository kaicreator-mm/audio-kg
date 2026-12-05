import copy
import hashlib
import json
import pathlib
import sys
import unittest
import technical_registry as t

ROOT=pathlib.Path(__file__).resolve().parents[3]
D=ROOT/"docs/architecture/v020/sap-v2"
sys.path.insert(0,str(ROOT/"pipelines/music-analysis/song_assets"))
import sap_v2_contract as sap

class Registry(unittest.TestCase):
    def setUp(self):
        self.seed=json.loads((D/"R00A-TECHNICAL-SEED.json").read_bytes())
        self.old_raw=(D/"R00-EVALUATION-REGISTRY.json").read_bytes()
        self.old=json.loads(self.old_raw)
        self.history={r["id"]:r for r in self.old["evidence"]}
        self.roles=set(sap.ROLES)
    def verify_git(self,asset):
        if asset["commit"]!=self.seed["source"]["commit"]:return False
        path=ROOT/asset["path"]
        if not path.is_file():return False
        raw=path.read_bytes()
        return hashlib.sha1(("blob "+str(len(raw))+chr(0)).encode()+raw).hexdigest()==asset["blob"]
    def build(self,*frags):
        return t.build(list(frags) or [self.seed],self.roles,self.history,
            verify_git=self.verify_git,verify_evidence=lambda *a:False,
            verify_qualification=lambda *a:False)
    def find(self,seed,id):
        return next(r for r in seed["records"] if r["id"]==id)
    def test_actual_seed_and_query(self):
        self.assertEqual(len(self.history),44)
        self.assertEqual(len(self.old["cards"]),12)
        self.assertEqual(hashlib.sha1(("blob "+str(len(self.old_raw))+chr(0)).encode()+self.old_raw).hexdigest(),
                         self.seed["source"]["r00_registry_blob"])
        i=self.build()
        self.assertEqual(len(i["records"]),64)
        self.assertEqual(set(i["roles"]),self.roles)
        self.assertEqual(len(self.roles),24)
        self.assertEqual({r["kind"] for r in i["records"].values()},set(t.KINDS))
        self.assertFalse(any(r["state"] in ("IMPLEMENTED","EVALUATED","ADAPTED","QUALIFIED") for r in i["records"].values()))
        q=t.query(i,"CAP-PITCH@1")
        self.assertTrue({"CAP-PITCH@1","IMPL-PITCH@1","ALG-PITCH@1","TOOL-LIBROSA@1","PAPER-PYIN@1"}<=set(q))
        self.assertIn("IMPL-PITCH@1",t.paper_implementations(i,"PAPER-PYIN@1")["implementations"])
        r=t.paper_implementations(i,"PAPER-BSROFORMER@1")
        self.assertEqual(r["implementations"]["IMPL-BSROFORMER@1"]["state"],"DEFERRED")
        self.assertEqual(i["roles"]["embeddings"]["capabilities"],[])
        self.assertTrue(i["roles"]["embeddings"]["gaps"])
    def test_fragment_merge_and_conflict(self):
        row=copy.deepcopy(self.find(self.seed,"CAP-PITCH"))
        row["id"]="CAP-R02BI-PITCH";row["scope"]="fixture contribution only"
        f={"format":t.FORMAT,"owner":"R02BI","records":[row],
           "roles":{"pitch":{"capabilities":["CAP-R02BI-PITCH@1"],"gap":"fixture negative history"}}}
        a=self.build(self.seed,f);b=self.build(f,self.seed)
        self.assertEqual(t.canonical(a),t.canonical(b))
        self.assertEqual(set(a["roles"]["pitch"]["capabilities"]),{"CAP-PITCH@1","CAP-R02BI-PITCH@1"})
        self.assertEqual(len(a["roles"]["pitch"]["gaps"]),2)
        f["records"][0]["id"]="CAP-PITCH";f["records"][0]["version"]=2
        with self.assertRaisesRegex(ValueError,"owner/kind conflict"):self.build(self.seed,f)
    def test_negative_boundaries(self):
        cases=[
            ("duplicate record revision",lambda x:x["records"].append(copy.deepcopy(x["records"][0]))),
            ("dangling/wrong typed",lambda x:self.find(x,"CAP-PITCH")["refs"].update(implementations=["TOOL-LIBROSA@1"])),
            ("historical evidence reference",lambda x:self.find(x,"CAP-PITCH").update(evidence=["EXP99"])),
            ("implementation git pin",lambda x:self.find(x,"IMPL-CLOCK")["assets"][0].update(blob="0"*40)),
            ("implementation license/runtime unresolved",lambda x:self.find(x,"IMPL-CLOCK").update(state="IMPLEMENTED",entry="NativeClock")),
            ("capability implementation not evaluated",lambda x:self.find(x,"CAP-PITCH").update(state="QUALIFIED")),
            ("role coverage incomplete",lambda x:x["roles"].pop("embeddings")),
            ("role capability mismatch",lambda x:x["roles"]["pitch"].update(capabilities=["CAP-BEATS@1"])),
        ]
        for pattern,mutate in cases:
            with self.subTest(pattern=pattern):
                x=copy.deepcopy(self.seed);mutate(x)
                with self.assertRaisesRegex(ValueError,pattern):self.build(x)
    def test_positive_exact_successor_and_consumer(self):
        # Explicitly synthetic qualification resolver; never a production grant.
        a="a"*64;q="b"*64;ev="R02BI:fixture-evaluation"
        impl=copy.deepcopy(self.find(self.seed,"IMPL-PITCH"))
        impl.update(id="IMPL-R02BI-FIXTURE",state="ADAPTED",entry="fixture",license_state="VERIFIED",
                    runtime_state="VERIFIED",adaptation_sha256=a,evidence=[ev])
        cap=copy.deepcopy(self.find(self.seed,"CAP-PITCH"))
        cap.update(id="CAP-R02BI-FIXTURE",state="QUALIFIED",adaptation_sha256=a,qualification_sha256=q,
                   refs={"implementations":["IMPL-R02BI-FIXTURE@1"]},evidence=[ev])
        combo=dict(id="COMBO-R02BI-FIXTURE",version=1,kind="COMBINATION",title="Fixture",
                   state="QUALIFIED",scope="fixture only",refs={"capabilities":["CAP-R02BI-FIXTURE@1"]},
                   adaptation_sha256=a,qualification_sha256=q,evidence=[ev])
        fragment=dict(format=t.FORMAT,owner="R02BI",records=[impl,cap,combo],
             roles={"pitch":{"capabilities":["CAP-R02BI-FIXTURE@1"],"gap":""}},
             evaluations=[dict(id=ev,receipt_sha256="c"*64,scope="fixture only",result="PASS")])
        def build(f):
            return t.build([self.seed,f],self.roles,self.history,verify_git=self.verify_git,
                   verify_evidence=lambda r,e:bool(e) and e[0].get("receipt_sha256")=="c"*64,
                   verify_qualification=lambda r,kind:True)
        idx=build(fragment);h=t.sha(t.canonical(idx))
        args=(idx,h,"pitch","CAP-R02BI-FIXTURE@1","IMPL-R02BI-FIXTURE@1","COMBO-R02BI-FIXTURE@1",a,q)
        self.assertEqual(json.loads(t.bind_consumer(*args,authorize=lambda _:True))["implementation"],"IMPL-R02BI-FIXTURE@1")
        with self.assertRaisesRegex(ValueError,"current authority"):t.bind_consumer(*args,authorize=lambda _:False)
        with self.assertRaisesRegex(ValueError,"registry anchor"):t.bind_consumer(idx,"0"*64,*args[2:],authorize=lambda _:True)
        with self.assertRaisesRegex(ValueError,"consumer qualification"):t.bind_consumer(*args[:4],"IMPL-PITCH@1",*args[5:],authorize=lambda _:True)
        with self.assertRaisesRegex(ValueError,"decision lineage"):t.bind_consumer(*args[:-1],"0"*64,authorize=lambda _:True)
        negative=copy.deepcopy(fragment);negative["evaluations"][0]["result"]="FAIL"
        with self.assertRaisesRegex(ValueError,"actual evidence unresolved"):build(negative)
        negative=copy.deepcopy(fragment);negative["evaluations"][0]["id"]="EXP01"
        with self.assertRaisesRegex(ValueError,"evaluation identity"):build(negative)
        with self.assertRaisesRegex(ValueError,"consumer qualification"):
            t.bind_consumer(self.build(),t.sha(t.canonical(self.build())),"pitch","CAP-PITCH@1","IMPL-PITCH@1",
                           "COMBO-VOCAL-ASSETS@1",a,q,authorize=lambda _:True)
if __name__=="__main__":unittest.main()
