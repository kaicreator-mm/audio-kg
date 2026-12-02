"""Does the differential harness bind its process to the run's child thread
environment? Runs main() once through the test module's fake Producer and
fake engine (the Main fixture of test_engine_gpu_differential) and prints what
the engine saw when it was first used. Works on the harness before and after
the binding, so that the two can be compared; it is a probe, not a test.
  usage: python akg-harness-thread-probe.py <research dir>
"""
import hashlib,json,pathlib,sys,unittest
research=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(research))
import engine_gpu_differential as g
info={'harness_sha256':hashlib.sha256(pathlib.Path(g.__file__).read_bytes()).hexdigest(),'has_thread_keys':hasattr(g,'THREAD_KEYS')}
if not hasattr(g,'THREAD_KEYS'):g.THREAD_KEYS=('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS','NUMEXPR_NUM_THREADS')   # the test module names the five variables; an older harness has no such constant
if not hasattr(g,'pools'):g.pools=lambda:None   # nor a pool reader; the fixture patches the names, an older harness never calls them
if not hasattr(g,'load_pools'):g.load_pools=lambda:None
import test_engine_gpu_differential as t
class Probe(t.Main):
    def runTest(self):
        code,printed,report,err=self.call()
        info.update(exit=code,status=report['status'],thread_environment_in_report=report.get('thread_environment'),thread_variables_when_the_engine_was_first_used=self.env_seen)
suite=unittest.TestSuite([Probe('runTest')]);r=unittest.TextTestRunner(stream=open(sys.stderr,'w') if False else __import__('io').StringIO(),verbosity=0).run(suite)
info['probe_errors']=[str(x[1])[:300] for x in r.errors+ r.failures]
print(json.dumps(info,sort_keys=True,default=str))
