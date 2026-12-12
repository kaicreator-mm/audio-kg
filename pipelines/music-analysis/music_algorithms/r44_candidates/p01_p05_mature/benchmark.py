"""Reexecute source-free tests and preserve paired metrics; no quality qualification."""
import json, platform, resource, statistics, time, unittest
import numpy as np, scipy
from mature import _slew_kernel, SR
from test_mature import Tests, ROWS, NEG

def scalar(g,rate):
    y=np.empty(len(g));y[0]=g[0]
    for i in range(1,len(g)):y[i]=y[i-1]+np.clip(g[i]-y[i-1],-rate,rate)
    return y

def run():
    res=unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not res.wasSuccessful():raise SystemExit(1)
    assert len(ROWS)==21 and len(NEG)==20
    g=np.random.default_rng(30).uniform(-18,18,24013);rate=60/SR;a=[];b=[]
    for _ in range(7):
        t=time.perf_counter();u=scalar(g,rate);a.append(time.perf_counter()-t)
        t=time.perf_counter();v=_slew_kernel(g,rate);b.append(time.perf_counter()-t)
        np.testing.assert_array_equal(u,v)
    return {'scope':'synthetic only; no execution authority or natural quality claim','runtime':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__},'rows':ROWS,'negative':NEG,'benchmark':{'kernel':'gain slew recurrence','frames':len(g),'scalar_seconds':a,'optimized_seconds':b,'scalar_median':statistics.median(a),'optimized_median':statistics.median(b),'speedup':statistics.median(a)/statistics.median(b),'max_delta':float(np.max(abs(u-v))),'combined_peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
if __name__=='__main__':print(json.dumps(run(),indent=2,allow_nan=False))
