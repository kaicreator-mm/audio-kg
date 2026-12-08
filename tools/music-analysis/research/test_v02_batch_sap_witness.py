import unittest
from v02_batch_sap_witness import check_scope
class Tests(unittest.TestCase):
 def test_scope(self):
  a=dict(format="audio-kg-batch-sap-local-admission/1",scope="RETAINED_MIX_SAP_ONLY",execution_authorized=True,acceptedClaims=0,batch="E09",comment_id=1,members=[19],membership_sha256="m",a02_sha256="a",p02_sha256="p",mix_sha256="x")
  r=dict(a,format="audio-kg-batch-sap-witness-request/2",admission_comment=1,ordinal=19)
  check_scope(r,a)
  for bad in (dict(r,ordinal=3),dict(r,batch="E08"),dict(r,mix_sha256="0"),dict(r,admission_comment=2)):
   with self.assertRaises(ValueError):check_scope(bad,a)
  for bad in (dict(a,execution_authorized=False),dict(a,members=[19,19])):
   with self.assertRaises(ValueError):check_scope(r,bad)
