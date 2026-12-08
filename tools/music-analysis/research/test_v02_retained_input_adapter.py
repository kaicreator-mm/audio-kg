import tempfile,pathlib,unittest
from v02_retained_input_adapter import safe,pin,unique,budget,resolve,dispatch_gate
import v02_durable_job as j
class Tests(unittest.TestCase):
 def test_paths(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/"file").write_text("{}");(p/"link").symlink_to(p/"file")
   self.assertEqual(safe(p,"file"),p/"file")
   for x in ("../file",str(p/"file"),"link"):
    with self.assertRaises(ValueError):safe(p,x)
 def test_pin(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/"f").write_bytes(b"{}")
   self.assertEqual(pin(p,"f",j.sha(b"{}")),{})
   with self.assertRaises(ValueError):pin(p,"f","0"*64)
 def test_duplicates(self):
  with self.assertRaises(ValueError):unique([dict(ordinal=1),dict(ordinal=1)],"ordinal")
 def test_capacity(self):
  r=dict(limit=1024,census_intervals=553,census_events=1000);c=dict(intervals=553,events=1000,relation_limit_24000_pass=True,feature_pair_limit_1M_pass=True,relation_candidates=100,legacy_feature_pair_upper=10000)
  budget(r,c)
  for bad in (dict(r,limit=512),dict(r,limit=2048),dict(r,census_events=999)):
   with self.assertRaises(ValueError):budget(bad,c)
  with self.assertRaises(ValueError):budget(r,dict(c,relation_candidates=24001))
 def test_descriptor_denial(self):
  with self.assertRaises(ValueError):resolve(None,b"{}",j.sha(b"{}"),authorize=lambda x:False)
  with self.assertRaises(ValueError):resolve(None,b"{}","0"*64,authorize=lambda x:True)
 def test_gate(self):
  r=dict(execution_authorized=False,status="PREPARED_NOT_ADMITTED_NOT_EXECUTED",membership=None,selected_count=0,dependency_state={"B03":"OPEN","D03":"LIMITED"},required_dependencies=["B03","D03"])
  with self.assertRaises(ValueError):dispatch_gate(r,authorize=lambda x:True)
  r.update(execution_authorized=True,status="ADMITTED",membership="a"*64,selected_count=20)
  with self.assertRaises(ValueError):dispatch_gate(r,authorize=lambda x:True)
  r["dependency_state"]={"B03":"ACCEPTED","D03":"ACCEPTED"}
  with self.assertRaises(ValueError):dispatch_gate(r,authorize=lambda x:False)
  self.assertEqual(dispatch_gate(r,authorize=lambda x:True),"READY_FOR_SEPARATE_EXACT_RUNTIME_PLAN")
