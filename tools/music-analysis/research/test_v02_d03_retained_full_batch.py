import unittest
from v02_d03_retained_full_batch import scope,intervals
class Tests(unittest.TestCase):
 def test_scope(self):
  a=dict(format="audio-kg-d03-local-admission/1",scope="CPU_FULL_CANDIDATE",execution_authorized=True,acceptedClaims=0,batch="E09",membership_sha256="m",members=[19,20],comment_id=1,a02_sha256="a",p02_sha256="p",mix_sha256="x",config_sha256="c")
  z=dict(a,format="audio-kg-d03-retained-full-batch/2",ordinal=19,admission_comment=1)
  scope(z,a)
  for bad in (dict(z,ordinal=3),dict(z,mix_sha256="0"),dict(z,batch="E08")):
   with self.assertRaises(ValueError):scope(bad,a)
  with self.assertRaises(ValueError):scope(z,dict(a,execution_authorized=False))
 def test_native_tail(self):
  self.assertEqual(intervals(900,100),([(0,800),(800,900)],900))
  self.assertEqual(intervals(999,100),([(0,800),(800,900)],900))
