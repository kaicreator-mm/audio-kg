import json,unittest
import sap_v2_contract as c
from pipeline_v2_normalize import sha
from s03_capacity_authorization import CapacityAuthorization
class Tests(unittest.TestCase):
 def fixture(self,batch="E09"):
  h="a"*64;parent=dict(source_sha256=h,build_id="b"*64,seal_sha256="c"*64)
  rec=dict(format="audio-kg-"+batch.lower()+"-d03-aggregate-candidate-receipt/1",parent=parent,terminal_sha256="d"*64,result_sha256="e"*64,view_sha256="f"*64,acceptedClaims=0,assets={k:"1"*64 for k in ("pitch","timbre","notes","activity")})
  r=c.canonical(rec);row=dict(ordinal=19,limit=512,parent=parent,terminal_sha256=rec["terminal_sha256"],result_sha256=rec["result_sha256"],view_sha256=rec["view_sha256"])
  cfg=dict(format="audio-kg-d03-successor-batch/2" if batch=="E09" else "audio-kg-d03-successor-batch/1",batch=batch,acceptedClaims=0,members=[row])
  plan=dict(source_sha256=h,observations=[dict(method=batch+"-D03-RETAINED-AGGREGATE",role=k,receipt_sha256=sha(r),payload_sha256=v) for k,v in rec["assets"].items()])
  return plan,r,cfg
 def test_both_batches(self):
  for batch in ("E08","E09"):
   p,r,a=self.fixture(batch);raw=c.canonical(p);ad=c.canonical(a);v=CapacityAuthorization(raw,r,ad,sha(ad),19)
   self.assertEqual(v.capacity_scope(p["source_sha256"],sha(raw),{sha(r)})["limit"],512)
 def test_mixed_refused(self):
  p,r,a=self.fixture();p["observations"][0]["method"]="E08-D03-RETAINED-AGGREGATE";ad=c.canonical(a)
  with self.assertRaises(ValueError):CapacityAuthorization(c.canonical(p),r,ad,sha(ad),19)
 def test_wrong_source_refused(self):
  p,r,a=self.fixture();a["members"][0]["parent"]["source_sha256"]="0"*64;ad=c.canonical(a)
  with self.assertRaises(ValueError):CapacityAuthorization(c.canonical(p),r,ad,sha(ad),19)
