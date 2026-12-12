"""Measure actual shared timing prefix for two independent vocal policies."""
import json,statistics,time
import numpy as np
import cross_stage as c
import workflows as w

def run(shared):
    x,s,d,n,ar,exc,fs=c.fixture(0);out=[];timing_calls=0;vocal_calls=0;stage0=None
    for cap in (9.,1.):
        if stage0 is None or not shared:
            timed,stage,tl=c.prepare('bench',x,s,d,n);timing_calls+=len(tl.calls);stage0=(timed,stage)
        else:timed,stage=stage0
        before=w.fp(timed);plans=c.make_plans(0,timed,stage,ar,exc,fs,cap)
        y,r,vl=c.apply('bench',x,timed,stage,plans);vocal_calls+=len(vl.rows)
        if w.fp(timed)!=before:raise ValueError('prefix mutation')
        out.append((y,r,vl.rows))
    return out,timing_calls,vocal_calls

def benchmark():
    a,na,va=run(False);b,nb,vb=run(True)
    def equal(a,b):return all(np.array_equal(x[0],y[0]) and x[1:]==y[1:] for x,y in zip(a,b))
    assert equal(a,b) and va==vb
    ts=[[],[]]
    for i in range(5):
        for j in (i%2,1-i%2):
            start=time.perf_counter();r,n,v=run(bool(j));ts[j].append(time.perf_counter()-start)
            assert equal(a,r) and (n,v)==((nb,vb) if j else (na,va))
    m=[statistics.median(q) for q in ts]
    return dict(scope='GENERATED_FIXTURES_ONLY',execution_authority=False,source_sha256=w.sha((c.HERE/'cross_stage.py').read_bytes()),repeats=5,independent_seconds=ts[0],shared_seconds=ts[1],median_independent=m[0],median_shared=m[1],speedup=m[0]/m[1],timing_calls=[na,nb],vocal_calls=[va,vb],exact_pcm_and_receipts=True,output_fingerprints=[w.fp(q[0]) for q in a],measurement='two actual timing+vocal alternative runs including fixture, catalog loads, validation and meters; excludes disk I/O of receipts')
if __name__=='__main__':print(json.dumps(benchmark(),indent=2,allow_nan=False))
