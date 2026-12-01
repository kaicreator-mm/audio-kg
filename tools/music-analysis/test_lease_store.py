import pathlib,tempfile,unittest,json
from lease_store import Store,parse
H='a'*64
ACK={'audio-kg':H,'mt-pruning-platform':H}
READY={'gpu_used_mib':0,'gpu_apps':0,'foreign_units':0,'foreign_processes':0,'disk_free_bytes':20*1024**3,'cpu_ready':True}
UNITS=[{'unit':'parent','invocation':'b'*64},{'unit':'child','invocation':'c'*64}]
END=[dict(u,state='exited',main_pid=0,control_pid=0,populated=0) for u in UNITS]
class Test(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.s=Store(self.t.name)
    def reserve(self,p='audio-kg',b='a',**kw):
        return self.s.reserve(p,b,H,kw.get('acks',ACK),UNITS,kw.get('probe',lambda:READY))
    def test_rotation_and_json(self):
        self.s.enqueue('audio-kg','a');self.s.enqueue('mt-pruning-platform','m')
        h=self.reserve();self.s.enqueue('audio-kg','a2')
        self.assertTrue(self.s.finish(h['lease_id'],END,True,lambda:READY))
        with self.assertRaises(ValueError):self.reserve(b='a2')
        m=self.reserve('mt-pruning-platform','m')
        self.s.finish(m['lease_id'],END,True,lambda:READY)
        self.assertEqual(self.reserve(b='a2')['project'],'audio-kg')
        for row in self.s.log.read_bytes().splitlines():self.assertIn('event',parse(row))
    def test_hold_child_unknown_and_wrong_identity(self):
        self.s.enqueue('audio-kg','a');h=self.reserve()
        for obs in (END[:1],END[:1]+[END[1]|{'populated':1}],END[:1]+[END[1]|{'invocation':'d'*64}],END[:1]+[END[1]|{'main_pid':False}]):
            with self.assertRaises(ValueError):self.s.finish(h['lease_id'],obs,True,lambda:READY)
        with self.assertRaises(ValueError):self.s.finish(h['lease_id'],END,False,lambda:READY)
        self.assertEqual(Store(self.t.name).read()['holder'],h)
        self.s.enqueue('mt-pruning-platform','m')
        with self.assertRaises(ValueError):self.reserve('mt-pruning-platform','m')
    def test_ack_and_postlock_probe(self):
        self.s.enqueue('audio-kg','a')
        with self.assertRaises(ValueError):self.reserve(acks={'audio-kg':H})
        for r in (READY|{'gpu_apps':None},READY|{'cpu_ready':False},READY|{'foreign_units':1}):
            with self.assertRaises(ValueError):self.reserve(probe=lambda:r)
        self.assertIsNone(self.s.read()['holder'])
    def test_journal_failure_leaves_hold(self):
        self.s.enqueue('audio-kg','a')
        def broken(*a):raise OSError('fixture')
        self.s.append=broken
        with self.assertRaises(OSError):self.reserve()
        self.assertIsNotNone(Store(self.t.name).read()['holder'])
    def test_finish_journal_failure_leaves_hold(self):
        self.s.enqueue('audio-kg','a');h=self.reserve()
        def broken(*a):raise OSError('fixture')
        self.s.append=broken
        with self.assertRaises(OSError):self.s.finish(h['lease_id'],END,True,lambda:READY)
        self.assertEqual(Store(self.t.name).read()['holder'],h)
    def test_lock_exclusion(self):
        with self.s.locked():
            with self.assertRaises(BlockingIOError):Store(self.t.name).enqueue('audio-kg','a')
    def test_invalid_history_holds(self):
        self.s.enqueue('audio-kg','a')
        with self.s.log.open('ab') as f:f.write(b'{broken')
        with self.assertRaises(ValueError):self.reserve()
        self.assertTrue(self.s.log.read_bytes().endswith(b'{broken'))
    def test_bad_state_and_duplicate_json(self):
        self.s.state.write_text('{"format":"x","format":"y"}')
        with self.assertRaises(ValueError):self.s.enqueue('audio-kg','a')
        self.assertEqual(self.s.state.read_text(),'{"format":"x","format":"y"}')
if __name__=='__main__':unittest.main()
