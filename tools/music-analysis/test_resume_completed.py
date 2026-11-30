import unittest,types,pathlib,tempfile,hashlib
from resume_completed import run_controller,classify,child_argv,snapshot_json,require_execution_manifest,EXECUTION_MANIFEST
class Test(unittest.TestCase):
 def test_noop(self):
  r=run_controller({'a','b'},lambda:{'a','b'},lambda:self.fail(),lambda:self.fail())
  self.assertEqual(r['invocations'],0)
 def test_partial_resume(self):
  done={'a'}
  def run():done.add('b');return 0,False
  r=run_controller({'a','b'},lambda:done,run,lambda:None)
  self.assertEqual((r['invocations'],r['completions']),(1,2))
 def test_bounded_busy(self):
  done=set();calls=[]
  def run():
   calls.append(1)
   if len(calls)==1:return 1,True
   done.add('a');return 0,False
  r=run_controller({'a'},lambda:done,run,lambda:None)
  self.assertEqual((r['invocations'],r['prestart_busy_retries']),(2,1))
 def test_exhausted(self):
  with self.assertRaises(RuntimeError):run_controller({'a'},lambda:set(),lambda:(1,True),lambda:None,2)
 def test_no_semantic_retry(self):
  calls=[]
  def run():calls.append(1);return 1,False
  with self.assertRaises(RuntimeError):run_controller({'a'},lambda:set(),run,lambda:None)
  self.assertEqual(len(calls),1)
 def test_zero_progress(self):
  with self.assertRaises(RuntimeError):run_controller({'a'},lambda:set(),lambda:(0,False),lambda:None)
 def test_unexpected_extra(self):
  done=set()
  def run():done.update({'a','b'});return 0,False
  with self.assertRaises(ValueError):run_controller({'a'},lambda:done,run,lambda:None)
 def test_multi_progress(self):
  done=set()
  def run():done.update({'a','b'});return 0,False
  with self.assertRaises(ValueError):run_controller({'a','b'},lambda:done,run,lambda:None)
 def test_classify_only_prestart(self):
  for code,out,err,expected in [(1,'','Traceback\nRuntimeError: GPU_BUSY_OR_UNKNOWN\n',True),(1,'{"counts":{"FAILED":1}}','RuntimeError: GPU_BUSY_OR_UNKNOWN',False),(1,'','ValueError: observation pitch frame',False),(0,'','RuntimeError: GPU_BUSY_OR_UNKNOWN',False)]:
   self.assertEqual(classify(types.SimpleNamespace(returncode=code,stdout=out,stderr=err)),expected)
 def test_child_exact_pins(self):
  P=pathlib.Path;root=P('/private/run');m=P('/private/manifest');p=P('/private/profile');e=P('/private/expected')
  pins={m:'a'*64,p:'b'*64,e:'c'*64};u=types.SimpleNamespace(__file__='/candidate/unified.py')
  x=types.SimpleNamespace(date='2026-11-30',gpu_root='/gpu',asr=['whisper','omni'],omni_root='/omni',plan='d'*64)
  argv=child_argv(u,x,root,m,p,e,pins)
  for flag,value in [('--expected-content',str(e)),('--expected-content-sha256',pins[e]),('--manifest-sha256',pins[m]),('--profile-sha256',pins[p]),('--expected-plan',x.plan),('--limit','1')]:
   self.assertEqual(argv.count(flag),1);self.assertEqual(argv[argv.index(flag)+1],value)
 def test_snapshot_same_bytes(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'selected.json';raw=b'{"a":"b"}';p.write_bytes(raw)
   h,obj=snapshot_json(p);self.assertEqual(h,hashlib.sha256(raw).hexdigest());self.assertEqual(obj,{'a':'b'})
   p.write_bytes(b'{"a":"b","a":"c"}')
   with self.assertRaisesRegex(ValueError,'duplicate JSON key'):snapshot_json(p)
 def test_historical_execution_refused(self):
  with self.assertRaisesRegex(ValueError,'verify-only'):require_execution_manifest('a'*64,False)
  require_execution_manifest('a'*64,True);require_execution_manifest(EXECUTION_MANIFEST,False)
if __name__=='__main__':unittest.main()
