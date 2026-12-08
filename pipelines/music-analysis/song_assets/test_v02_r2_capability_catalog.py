import json,pathlib,tempfile,unittest
from v02_r2_capability_catalog import project,select,read,blob
ROOT=pathlib.Path(__file__).resolve().parents[3]
class Catalog(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.v=project(ROOT)
 def test_history(self):
    self.assertEqual((len(self.v["records"]),len(self.v["combinations"]),len(self.v["E08"]["decisions"])),(20,13,11))
    self.assertFalse(self.v["dispatch_authorized"])
 def test_lookup(self):
    self.assertTrue(select(self.v,"harmony")["rows"])
    self.assertEqual(select(self.v,"lyrics")["status"],"NO_MATCH_IN_EVALUATED_CATALOG")
    with self.assertRaises(ValueError):select(self.v,"invented")
 def test_all_limited(self):
    for v in self.v["records"].values():
        self.assertFalse(v["dispatch_authorized"]);self.assertEqual(v["independent_accuracy"],"NOT_ASSESSED")
 def test_pin(self):
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d);(p/"x").write_bytes(b"{}")
        self.assertEqual(read(p,"x",blob(b"{}")),{})
        with self.assertRaises(ValueError):read(p,"x","0"*40)
