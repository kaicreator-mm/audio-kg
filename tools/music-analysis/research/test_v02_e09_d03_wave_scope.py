import unittest,tempfile,pathlib
import v02_durable_job as j
from v02_e09_d03_wave_scope import check_members,read_descriptor
class Tests(unittest.TestCase):
 def test_members(self):
  check_members([5,8],[5,8,19,20],[19,20])
  for members in ([5,5],[5,19],[3],[5,8,20],[],[True]):
   with self.assertRaises(ValueError):check_members(members,[5,8,19,20],[19,20])
 def test_descriptor(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/"d.json";v=dict(format="audio-kg-e09-d03-wave-descriptor/1",acceptedClaims=0,batch="E09",execution_authorized=True)
   raw=j.canonical(v);p.write_bytes(raw);self.assertEqual(read_descriptor(p,j.sha(raw)),v)
   with self.assertRaises(ValueError):read_descriptor(p,"0"*64)
   v["execution_authorized"]=False;raw=j.canonical(v);p.write_bytes(raw)
   with self.assertRaises(ValueError):read_descriptor(p,j.sha(raw))
