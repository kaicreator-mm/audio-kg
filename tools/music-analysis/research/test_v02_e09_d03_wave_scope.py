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

 def test_recovery(self):
  from v02_e09_d03_wave_scope import recovery_policy,model_seconds
  h="1"*64; p="2"*64
  r=dict(ordinal=13,terminal_sha256=h,plan_sha256=p,head="3"*40,model_seconds=720,wall_seconds=1080)
  prior={13:dict(state="FAILED",worker_exit=1,validator_exit=None,terminal_sha256=h,plan_sha256=p),18:dict(state="DONE")}
  self.assertEqual(recovery_policy([13],[13,18],prior,r),(720,1080,1))
  self.assertEqual(recovery_policy([5],[5,13],prior,None),(450,600,2))
  for members,change in (([13,18],{}),([18],{"ordinal":18}),([13],{"terminal_sha256":"4"*64}),([13],{"wall_seconds":600}),([13],{"model_seconds":900})):
   with self.assertRaises((ValueError,KeyError)): recovery_policy(members,[13,18],prior,dict(r,**change))
  with self.assertRaises(ValueError): recovery_policy([13],[13],prior,None)
  self.assertEqual(model_seconds({"ordinal":13,"recovery_budget":r},{"members":[13],"recovery_budget":r}),720)
  self.assertEqual(model_seconds({"ordinal":13},{"members":[13]}),450)
  with self.assertRaises(ValueError): model_seconds({"ordinal":13},{"members":[13],"recovery_budget":r})
  with self.assertRaises(ValueError): model_seconds({"ordinal":18,"recovery_budget":r},{"members":[18],"recovery_budget":r})
