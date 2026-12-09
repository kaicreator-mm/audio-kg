import copy,json,os,tempfile,unittest
from pathlib import Path
from v02_r2_capability_catalog import REGISTRY,build,for_consumer

class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=Path(os.environ["AKG_CATALOG_FIXTURE"])
        cls.blobs=json.loads((cls.root/"exact-blobs.json").read_text())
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
