"""Cold cost and warmed full-chain paired timings; no speedup promise."""
import json,time,statistics,resource
import numpy as np
import linked_block as m
import workflows as w

def main():
    x,h,s=m.fixture(2);block=8192
    a0=time.perf_counter();a,ra=m.run(x,h,s,block);scalar_first=time.perf_counter()-a0
    a0=time.perf_counter();b,rb=m.run(x,h,s,block,backend='jit');jit_first=time.perf_counter()-a0
    np.testing.assert_array_equal(a,b)
    ts=[[],[]]
    for i in range(7):
        for j in ((0,1) if i%2==0 else (1,0)):
            start=time.perf_counter();y,r=m.run(x,h,s,block,backend=('scalar','jit')[j]);ts[j].append(time.perf_counter()-start);np.testing.assert_array_equal(y,a)
    med=[statistics.median(t) for t in ts]
    print(json.dumps(dict(scope='GENERATED_FIXTURES_ONLY',execution_authority=False,source_sha256=w.sha((m.HERE/'linked_block.py').read_bytes()),frames=len(x),channels=2,block=block,ir_frames=len(h),scalar_first_seconds=scalar_first,jit_first_seconds=jit_first,seconds=ts,medians=med,speedup=med[0]/med[1],exact_pcm=True,combined_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,limitations='Cold first JIT call includes lazy import/compile, warmed full in-memory chain includes receipts, excludes disk IO; combined peak RSS not per route; no production speedup or per-route memory claim.'),indent=2,allow_nan=False))
if __name__=='__main__':main()
