import unittest,types
from resume_completed import run_controller,classify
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
if __name__=='__main__':unittest.main()
