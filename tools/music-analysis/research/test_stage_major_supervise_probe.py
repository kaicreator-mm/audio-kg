"""Real transient-unit probe of stage_major_supervisor on a cgroup v2 user
manager with a harmless CPU-only child. Skipped where no user systemd or no
kernel memory.peak counter exists. Not a pipeline or V100 measurement."""
import json,pathlib,subprocess,sys,tempfile,unittest,unittest.mock
from stage_major import read_json
P=pathlib.Path
def available():
    try:
        r=subprocess.run(['systemctl','--user','is-system-running'],capture_output=True,text=True,timeout=10)
        rel=P('/proc/self/cgroup').read_text().strip().split('::',1)[1]
        return r.stdout.strip() in ('running','degraded') and (P('/sys/fs/cgroup')/rel.lstrip('/')/'memory.peak').is_file()
    except Exception:return False
@unittest.skipUnless(sys.platform.startswith('linux') and available(),'user systemd with cgroup v2 memory.peak required')
class Test(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.d=P(self.t.name);self.work=self.d/'work';self.work.mkdir(mode=0o700)
        import stage_major_supervisor
        self.s=stage_major_supervisor;self.limits={'memory_max':256*1024**2,'memory_swap_max':0,'tasks_max':16,'runtime_max_us':20000000}
    def request(self):
        from stage_major_cpu import write
        p=write(self.work/'request.json',{'phase':'probe','limits':self.limits,'inputs':{}});p=P(p);p.chmod(0o400);return p
    def test_supervised_child(self):
        cmd=[sys.executable,'-c',"import pathlib,sys,time;time.sleep(1.2);pathlib.Path(sys.argv[1]).write_text('{}')",str(self.work/'child-result.json')]
        o=self.s.supervise(self.request(),self.work,sys.executable,cmd,{'CUDA_VISIBLE_DEVICES':'','PYTHONDONTWRITEBYTECODE':'1'},gpu=False,tree=self.work)
        self.assertEqual(set(o),{'request_sha256','result_sha256','invocation_id','exit_code','result','main_pid','control_pid','active_state','effective_limits','memory_peak','swap_peak'})
        self.assertEqual((o['exit_code'],o['result'],o['main_pid'],o['control_pid'],o['active_state'],o['swap_peak']),(0,'success',0,0,'inactive',0));self.assertEqual(o['effective_limits'],self.limits)
        self.assertTrue(0<o['memory_peak']<=self.limits['memory_max'] and len(o['invocation_id'])==32)
        t=self.s.telemetry(self.work);self.assertEqual(t['invocation_id'],o['invocation_id'])
        self.assertTrue(t['child_wall_ns']>10**9 and t['unit_wall_ns']>=t['child_wall_ns'] and t['cpu_usage_usec']>0 and t['alive_samples']>=1 and t['gpu_samples']==0,t)
        self.assertTrue(t['memory_peak']>=t['alive_memory_current_peak']>0 and t['pids_peak']>=2 and t['tree_bytes_peak']>=2,t)
        # memory.peak counts anonymous memory and file pages together; the live samples keep them apart.
        live=[r for r in (json.loads(l) for l in (self.work/'resource-samples.jsonl').read_text().splitlines() if l.strip()) if r.get('alive')]
        self.assertTrue(live and all(isinstance(r.get('anon'),int) and isinstance(r.get('file'),int) for r in live) and 0<t['alive_anon_peak']<=t['alive_memory_current_peak'] and t['alive_file_peak'] is not None,t)
        self.assertEqual(read_json(self.work/'manager-end.json')['RuntimeMaxUSec'],'20s')
        self.assertEqual(t['manager_terminal']['ExecMainExitTimestampMonotonic'].isdigit(),True)
        self.assertEqual(read_json(self.work/'manager-retired.json')['ActiveState'],'inactive');self.assertEqual(read_json(self.work/'cgroup-start.json')['invocation_id'],o['invocation_id'])
        self.assertEqual(subprocess.run(['systemctl','--user','is-active',t['unit']],capture_output=True,text=True).stdout.strip(),'inactive')
    def test_failed_child_keeps_evidence(self):
        cmd=[sys.executable,'-c',"import sys;sys.stderr.write('probe failure\\n');sys.exit(3)"]
        # Units do not inherit the test runner's environment: keep the no-bytecode flag explicit so the tree stays clean.
        with self.assertRaisesRegex(ValueError,'exit code 3'):self.s.supervise(self.request(),self.work,sys.executable,cmd,{'CUDA_VISIBLE_DEVICES':'','PYTHONDONTWRITEBYTECODE':'1'},gpu=False,tree=self.work)
        self.assertEqual(read_json(self.work/'cgroup-observed.json')['child_returncode'],3);self.assertIn('probe failure',P(self.work/'child-stderr.txt').read_text())
        self.assertTrue((self.work/'manager-launch.json').is_file() and not (self.work/'child-result.json').exists())
        self.assertEqual(read_json(self.work/'manager-retired.json')['ActiveState'],'inactive')
    def test_cgroup_gone_between_query_and_read(self):
        # Seen on V100 as ENODEV on the twelfth supervised child: the child had
        # ended and systemd had already removed its cgroup when the supervisor
        # read it. That is a terminal to observe, not a child failure.
        import errno
        real=self.s.live;calls=[]
        def flaky(group):
            calls.append(group)
            if len(calls)==1:raise OSError(errno.ENODEV,'No such device')
            return real(group)
        cmd=[sys.executable,'-c',"import pathlib,sys,time;time.sleep(1.0);pathlib.Path(sys.argv[1]).write_text('{}')",str(self.work/'child-result.json')]
        with unittest.mock.patch.object(self.s,'live',flaky):
            o=self.s.supervise(self.request(),self.work,sys.executable,cmd,{'CUDA_VISIBLE_DEVICES':'','PYTHONDONTWRITEBYTECODE':'1'},gpu=False,tree=self.work)
        self.assertEqual((o['exit_code'],o['result'],o['active_state']),(0,'success','inactive'));self.assertGreater(len(calls),1)
        rows=[json.loads(l) for l in (self.work/'resource-samples.jsonl').read_text().splitlines() if l.strip()]
        self.assertEqual([r.get('cgroup_vanished') for r in rows if 'cgroup_vanished' in r],[errno.ENODEV]);self.assertTrue(any(r.get('alive') for r in rows))
        self.assertEqual(read_json(self.work/'manager-retired.json')['ActiveState'],'inactive')
    def test_exited_unit_retired_after_supervisor_error(self):
        # A supervisor-side error after the child finished must not leave our
        # exited unit behind, and must not touch a unit that is still running.
        cmd=[sys.executable,'-c',"import pathlib,sys;pathlib.Path(sys.argv[1]).write_text('{}')",str(self.work/'child-result.json')]
        with unittest.mock.patch.object(self.s,'normalize',side_effect=RuntimeError('supervisor-side error')):
            with self.assertRaisesRegex(RuntimeError,'supervisor-side error'):self.s.supervise(self.request(),self.work,sys.executable,cmd,{'CUDA_VISIBLE_DEVICES':'','PYTHONDONTWRITEBYTECODE':'1'},gpu=False,tree=self.work)
        unit=read_json(self.work/'manager-launch.json')['unit'];self.assertEqual(read_json(self.work/'manager-retired.json')['ActiveState'],'inactive')
        self.assertEqual(subprocess.run(['systemctl','--user','is-active',unit],capture_output=True,text=True).stdout.strip(),'inactive')
        self.assertTrue((self.work/'cgroup-observed.json').is_file())   # every observation kept
    def test_limit_drift_refused(self):
        # A request is compared with the manager and cgroup, never trusted by itself.
        cmd=[sys.executable,'-c',"import pathlib,sys;pathlib.Path(sys.argv[1]).write_text('{}')",str(self.work/'child-result.json')]
        with self.assertRaises(ValueError):self.s.supervise(self.request(),self.work,sys.executable,cmd,{'CUDA_VISIBLE_DEVICES':'','NOT_ALLOWED':'1'})
        self.assertFalse((self.work/'manager-launch.json').exists())
if __name__=='__main__':unittest.main()
