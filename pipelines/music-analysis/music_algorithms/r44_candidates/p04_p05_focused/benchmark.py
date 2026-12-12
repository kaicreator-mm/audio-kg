"""Actual synthetic paired observations and same-objective dense/banded solver timing."""
import json,platform,resource,time,unittest,sys
import numpy as np
import scipy
from scipy import linalg
from adaptive_repair import _smooth_fit
from test_adaptive_repair import Tests,ROWS,NEG,COMPOSITION

def dense(v,w,lam):
    n=len(v);a=np.diag(w+2*lam);a[0,0]-=lam;a[-1,-1]-=lam;i=np.arange(n-1);a[i,i+1]=-lam;a[i+1,i]=-lam
    return linalg.solve(a,w*v,assume_a='pos')
def main():
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Tests);r=unittest.TextTestRunner(stream=sys.stderr,verbosity=1).run(suite)
    if not r.wasSuccessful():raise SystemExit(1)
    rng=np.random.default_rng(92);n=1000;v=rng.normal(size=n);w=rng.uniform(.1,1,n);lam=5.;a=dense(v,w,lam);b=_smooth_fit(v,w,lam);assert np.max(abs(a-b))<1e-12
    t0=[];t1=[]
    for i in range(9):
        for k in ([0,1] if i%2==0 else [1,0]):
            st=time.perf_counter();q=(dense if k==0 else _smooth_fit)(v,w,lam);(t0 if k==0 else t1).append(time.perf_counter()-st);assert np.max(abs(q-b))<1e-12
    m0=float(np.median(t0));m1=float(np.median(t1))
    print(json.dumps({'runtime':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'cpu_only':True},'rows':ROWS,'negative':NEG,'composition':COMPOSITION,'optimization':{'kernel':'same weighted tridiagonal objective; dense SPD solve vs banded solve, including matrix construction','n':n,'baseline_seconds':t0,'optimized_seconds':t1,'baseline_median':m0,'optimized_median':m1,'speedup':m0/m1,'max_delta':float(np.max(abs(a-b)))},'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'scope':'synthetic fixture only; no natural quality, no authority'},indent=2,allow_nan=False,default=lambda v:v.item() if isinstance(v,np.generic) else (_ for _ in ()).throw(TypeError(type(v).__name__))))
if __name__=='__main__':main()
