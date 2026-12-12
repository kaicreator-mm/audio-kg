"""Actual same-law paired runs. No performance guarantee."""
import json, statistics,time,resource
import numpy as np
import block_chain as c
import workflows as w

def main():
    x,h,s=c.fixture(1);block=4096
    a,ra=c.run(x,h,s,block,cache=False);b,rb=c.run(x,h,s,block,cache=True)
    np.testing.assert_array_equal(a,b)
    ts=[[],[]]
    for i in range(7):
        for j in (range(2) if i%2==0 else (1,0)):
            start=time.perf_counter();y,r=c.run(x,h,s,block,cache=bool(j));ts[j].append(time.perf_counter()-start);np.testing.assert_array_equal(y,a)
    med=[statistics.median(t) for t in ts]
    print(json.dumps(dict(scope='GENERATED_FIXTURES_ONLY',execution_authority=False,source_sha256=w.sha((c.HERE/'block_chain.py').read_bytes()),frames=len(x),block=block,ir_frames=len(h),seconds=ts,medians=med,speedup=med[0]/med[1],exact_pcm=True,transforms=[ra['ir_transforms'],rb['ir_transforms']],combined_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,limitations='includes complete in-memory chain and receipts, not disk IO; combined peak RSS not per-route; no guarantee of acceleration'),indent=2,allow_nan=False))
if __name__=='__main__':main()
