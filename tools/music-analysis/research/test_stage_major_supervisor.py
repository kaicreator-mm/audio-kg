import pathlib,tempfile,unittest
from stage_major_supervisor import micros,normalize,cg_limits,vanished,populated
class Test(unittest.TestCase):
    def test_time(self):
        self.assertEqual(micros('3min'),180000000);self.assertEqual(micros('1min 30s'),90000000)
        with self.assertRaises(ValueError):micros('infinity')
    def test_normalize(self):
        i='a'*32;g='/user.slice/akg.service'
        s={'InvocationID':i,'ControlGroup':g}
        e={'InvocationID':i,'ActiveState':'active','SubState':'exited','Result':'success','ExecMainCode':'1','ExecMainStatus':'0','MainPID':'0','ControlPID':'0','MemoryMax':'10000','MemorySwapMax':'0','TasksMax':'8','RuntimeMaxUSec':'20s'}
        c={'invocation_id':i,'group':g,'memory_max':10000,'memory_swap_max':0,'tasks_max':8,'memory_peak':1000,'swap_peak':0}
        l={'memory_max':10000,'memory_swap_max':0,'tasks_max':8,'runtime_max_us':20000000}
        self.assertEqual(normalize(s,e,c,l,'a','b')['memory_peak'],1000)
        with self.assertRaises(ValueError):normalize(s,e|{'MainPID':'9'},c,l,'a','b')
        with self.assertRaises(ValueError):normalize(s,e,c|{'swap_peak':1},l,'a','b')
        with self.assertRaises(ValueError):normalize(s,e,c|{'invocation_id':'b'*32},l,'a','b')
        with self.assertRaises(ValueError):normalize(s,e,c,l|{'memory_max':9999},'a','b')
    def test_unbounded_limit_refused(self):
        z={'memory.max':'max','memory.swap.max':'0','pids.max':'64'}
        with self.assertRaises(ValueError):cg_limits(z)
        with self.assertRaises(ValueError):cg_limits(z|{'memory.max':'0','pids.max':'max'})
        self.assertEqual(cg_limits(z|{'memory.max':'1073741824','pids.max':'max'}|{'pids.max':'128'}),{'memory_max':1073741824,'memory_swap_max':0,'tasks_max':128})
    def test_vanished_cgroup_errors(self):
        import errno
        self.assertTrue(vanished(OSError(errno.ENODEV,'x')) and vanished(OSError(errno.ENOENT,'x')))
        self.assertFalse(vanished(OSError(errno.EACCES,'x')) or vanished(PermissionError('x')) or vanished(ValueError('x')))
        with tempfile.TemporaryDirectory() as t:
            d=pathlib.Path(t);self.assertEqual(populated(d),[])   # gone: no lines, not an error
            (d/'cgroup.events').write_text('populated 1'+chr(10)+'frozen 0'+chr(10));self.assertEqual(populated(d),['populated 1','frozen 0'])
if __name__=='__main__':unittest.main()
