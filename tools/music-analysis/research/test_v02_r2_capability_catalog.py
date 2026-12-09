import copy,json,os,tempfile,unittest,subprocess
from pathlib import Path
from v02_r2_capability_catalog import REGISTRY,TECH_INDEX,build,for_consumer,evidence_route,feedback_target,DIMENSION_ROUTES

class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture=os.environ.get("AKG_CATALOG_FIXTURE")
        cls.root=Path(fixture) if fixture else Path(__file__).resolve().parents[3]
        if fixture:
            cls.blobs=json.loads((cls.root/"exact-blobs.json").read_text())
        else:
            raw=subprocess.check_output(["git","-C",str(cls.root),"ls-tree","-r","-z","HEAD"])
            cls.blobs={}
            for item in raw.split(b"\0"):
                if not item:continue
                meta,path=item.split(b"\t",1)
                _,kind,sha=meta.decode().split()
                if kind=="blob":cls.blobs[path.decode()]=sha
        cls.c=build(cls.root,cls.blobs)
    def test_inventory(self):
        self.assertEqual(len(self.c["capabilities"]),20)
        self.assertEqual(len(self.c["combinations"]),13)
        self.assertEqual(len({x["source_locator"] for x in self.c["capabilities"].values()}),15)
    def test_evidence(self):
        for x in self.c["capabilities"].values():
            self.assertTrue(x["historical_evidence"])
            self.assertTrue(x["limitations"])
            self.assertEqual(x["qualification"],"LIMITED")
            self.assertEqual(x["independent_accuracy"],"NOT_ASSESSED")
            self.assertEqual(x["rights"],"UNKNOWN_NO_NEW_USE")
            self.assertFalse(x["dispatch_authorized"])
    def test_consumers(self):
        for k in ("B03","C03"): self.assertEqual(len(for_consumer(self.c,k)),20)
        with self.assertRaises(ValueError): for_consumer(self.c,"B5")
    def test_determinism(self):
        self.assertEqual(build(self.root,self.blobs),self.c)
    def test_missing_source_pin(self):
        b=copy.copy(self.blobs)
        b.pop(next(iter(self.c["capabilities"].values()))["source_locator"])
        with self.assertRaisesRegex(ValueError,"asset drift"): build(self.root,b)
    def test_wrong_test_pin(self):
        b=copy.copy(self.blobs)
        p=next(k for k in b if k.endswith("test_features_structure.py"));b[p]="0"*40
        with self.assertRaisesRegex(ValueError,"asset drift"): build(self.root,b)
    def test_registry_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/REGISTRY;p.parent.mkdir(parents=True)
            p.write_bytes((self.root/REGISTRY).read_bytes()+b" ")
            with self.assertRaisesRegex(ValueError,"registry drift"): build(Path(d),self.blobs)
    def test_combinations(self):
        for c in self.c["combinations"].values():
            self.assertTrue(set(c["members"])<=set(self.c["capabilities"]))
            self.assertFalse(c["dispatch_authorized"])

    def test_exact_source_and_suite_locators(self):
        for x in self.c["capabilities"].values():
            start,end=x["source_lines"]
            self.assertTrue(0<start<=end)
            self.assertTrue(x["test_methods"])
            self.assertTrue(x["dependencies"]["static_imports"])
            self.assertEqual(x["test_scope"],"SUITE_LOCATOR_NOT_FULL_COVERAGE")
    def test_narrow_routes(self):
        self.assertEqual(len(DIMENSION_ROUTES),11)
        for d in DIMENSION_ROUTES:
            r=evidence_route(self.c,d)
            self.assertFalse(r["dispatch_authorized"])
            self.assertTrue(all(d in x["dimensions"] for x in r["capabilities"]))
        self.assertEqual(evidence_route(self.c,"lyrics")["status"],"NO_DETERMINISTIC_ROUTE")
        self.assertEqual(evidence_route(self.c,"overall")["capabilities"],[])
        self.assertEqual(len(evidence_route(self.c,"harmony")["capabilities"]),5)
        with self.assertRaises(ValueError):evidence_route(self.c,"invalid")
    def test_exact_feedback_target(self):
        for key in self.c["capabilities"]:
            self.assertEqual(feedback_target(self.c,key)["id"],key)
        with self.assertRaises(ValueError):feedback_target(self.c,"pitch")

    def test_technical_lineage(self):
        rows=self.c["capabilities"]
        self.assertEqual(rows["R82-EVAL-CQT-FIXED-1"]["technical_lineage"]["status"],"EXACT_IMPLEMENTATION_LINK")
        self.assertEqual(rows["R82-EVAL-RECURRENCE-SEQUENCES-1"]["technical_lineage"]["status"],"RELATED_HISTORICAL_CAPABILITY_ONLY")
        self.assertEqual(rows["R82-EVAL-STFT-1"]["technical_lineage"]["status"],"NO_EXPLICIT_LINK")
        self.assertEqual(self.c["historical_operational_failures"]["count"],10)
        self.assertEqual(self.c["research_candidates"]["record_count"],131)
        self.assertTrue(all(x["training_rights"]=="NOT_AUTHORIZED" for x in rows.values()))
    def test_index_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for rel in (REGISTRY,TECH_INDEX):
                p=root/rel;p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes((self.root/rel).read_bytes()+(b" " if rel==TECH_INDEX else b""))
            with self.assertRaisesRegex(ValueError,"technical index drift"):build(root,self.blobs)
