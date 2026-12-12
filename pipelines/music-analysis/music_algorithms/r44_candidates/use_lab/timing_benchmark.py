"""Matched scoring-only comparison using actual rendered gap outputs."""
import json,time,statistics
import numpy as np
import timing as t
import workflows as w

def run():
    x,s,d,n=t.fixture(0);lab=t.Lab();gaps=t.geometry(x,s,d,n);items=[]
    for i,(a,b,c,e) in enumerate(gaps):
        v=x[a:b]
        for k in (t.WS,t.PV):
            y,ok,_=lab.call('benchmark',k,v,e-c);assert ok
            items.append((v,y,i>0,i<len(gaps)-1))
    def score(shared):
        out=[];prev=None;source=None
        for v,y,l,r in items:
            if shared and prev is not v:source=t.profile(v);prev=v
            profiles=(*source,*t.profile(y)) if shared else None
            for f in t.FADES:
                z,m=t.measure(v,y,l,r,f,profiles);out.append((z,m))
        return out
    a,b=score(False),score(True)
    assert all(np.array_equal(x,y) and m==n for (x,m),(y,n) in zip(a,b))
    old=[];new=[]
    for i in range(9):
        for shared in (False,True) if i%2==0 else (True,False):
            start=time.perf_counter();z=score(shared);elapsed=time.perf_counter()-start;(new if shared else old).append(elapsed)
            assert all(np.array_equal(x,y) and m==n for (x,m),(y,n) in zip(a,z))
    return dict(source_sha256=w.sha((t.HERE/'timing.py').read_bytes()),scope='SCORING_KERNEL_ONLY_EXCLUDES_DSP_AND_FINAL_PEAK',execution_authority=False,items=len(items),variants=len(a),source_profiles_before=24,output_profiles_before=24,source_profiles_after=4,output_profiles_after=8,paired_trials=9,old_seconds=old,new_seconds=new,old_median=statistics.median(old),new_median=statistics.median(new),speedup=statistics.median(old)/statistics.median(new),exact_pcm_and_metrics=True,render_receipts=lab.calls)
if __name__=='__main__':print(json.dumps(run(),indent=2,allow_nan=False))
