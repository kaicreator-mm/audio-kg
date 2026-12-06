import copy,json,pathlib,unittest
import r04_evidence_index as r
ROOT=pathlib.Path(__file__).resolve().parents[3]
D=ROOT/r.D
class R04Evidence(unittest.TestCase):
    def setUp(self):
        self.doc=json.loads((D/"R04-EVIDENCE-LOCATORS.json").read_bytes())
        self.base=self.doc["base"];self.locators=self.doc["locators"]
    def test_actual_index_and_historical_bytes(self):
        idx,report,receipts=r.assemble(ROOT,self.base,self.locators)
        self.assertEqual((report["records"],report["roles"],len(report["evaluations"])),(122,24,22))
        self.assertEqual((report["unique_receipts"],report["exact_asset_tuples"]),(21,82))
        self.assertEqual(report["production_qualified"],0)
        self.assertEqual(report["registry_sha256"],"7b0a051af197e653964d4363062eb5b06048dbc59bd08c39633351035eb8accf")
        for k,v in report["evaluations"].items():self.assertEqual(r.sha(receipts[v["receipt_sha256"]]),v["receipt_sha256"])
        self.assertEqual(report["evaluations"]["R02BI:harmonic-envelope-negative-1"]["result"],"FAIL")
        self.assertTrue(any(v["locator"]["path"].endswith(".md") for v in report["evaluations"].values()))
    def test_receipt_missing_rejected(self):
        loc=copy.deepcopy(self.locators);loc.pop(next(iter(loc)))
        with self.assertRaisesRegex(ValueError,"receipt coverage"):r.assemble(ROOT,self.base,loc)
    def test_wrong_revision_or_blob_rejected(self):
        loc=copy.deepcopy(self.locators)
        k=next(k for k,v in loc.items() if v["path"].endswith(".md") and r.git(ROOT,"rev-parse",self.base+":"+v["path"]).decode().strip()!=v["blob"])
        loc[k]["commit"]=self.base
        with self.assertRaisesRegex(ValueError,"Git byte pin"):r.assemble(ROOT,self.base,loc)
    def test_swapped_receipt_rejected(self):
        loc=copy.deepcopy(self.locators);a,b=list(loc)[:2];loc[a]=loc[b]
        with self.assertRaisesRegex(ValueError,"receipt digest"):r.assemble(ROOT,self.base,loc)
if __name__=="__main__":unittest.main()
