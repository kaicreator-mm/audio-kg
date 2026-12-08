import json,tempfile,pathlib,unittest
import sap
from v02_retained_stage_scope import validate
class Tests(unittest.TestCase):
 def test_scope(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/"admission.json"
   v=dict(scope="RETAINED_P02_FULL_MIX_LOCAL",execution_authorized=True,batch="E09",membership_sha256="a"*64,a02_sha256="b"*64,comment_id=1,acceptedClaims=0,stages=["prepare","mix"],members=[1],p02_sha256="c"*64,binding_sha256="d"*64)
   raw=sap.canonical(v);p.write_bytes(raw)
   z=dict(v,admission_path=str(p),admission_sha256=sap.digest(raw),admission_comment=1,ordinal=1)
   validate(z,"prepare");validate(z,"mix")
   for bad in (dict(z,ordinal=2),dict(z,batch="E08"),dict(z,admission_sha256="0"*64),dict(z,p02_sha256="0"*64)):
    with self.assertRaises(ValueError):validate(bad,"mix")
