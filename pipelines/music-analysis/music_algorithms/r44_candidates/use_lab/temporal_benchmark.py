"""Paired replay of two temporal budgets with identical shared preparation."""
import json,time,statistics
import temporal_budget as t
import workflows as w

def run():
    lead,bg,band=t.fixture(1);kwargs=[dict(max_step=.25),dict(max_step=.10)]
    def eager():return [t.render(lead,bg,band,**kw) for kw in kwargs]
    def shared():
        prep=t.prepare(lead,bg,band);return [t.solve(lead,band,prep,**kw) for kw in kwargs]
    def fp(rows):return [[w.fp(y) if y is not None else None,d] for y,d in rows]
    ref=fp(eager());assert ref==fp(shared()) and all(r[0] is not None for r in ref)
    times={'separate':[],'shared':[]};
    for i in range(5):
        routes=[('separate',eager),('shared',shared)]
        for name,fn in routes if i%2==0 else routes[::-1]:
            start=time.perf_counter();r=fn();times[name].append(time.perf_counter()-start);assert fp(r)==ref
    med={k:statistics.median(v) for k,v in times.items()}
    start=time.perf_counter();t.q.mix_budget(lead,bg,band,min_lead=.95);constant=time.perf_counter()-start
    start=time.perf_counter();t.render(lead,bg,band);temporal=time.perf_counter()-start
    return dict(scope='two slope-bound requests, includes basis/interpolation/LP/final meter, excludes dither and IO',frames=len(lead),trials=times,median_seconds=med,speedup=med['separate']/med['shared'],preparation_calls=[2,1],exact_output_and_receipts=True,outputs=ref,single_request_diagnostic_seconds={'constant':constant,'temporal':temporal},source_sha256=w.sha(t.Path(t.__file__).read_bytes()))
if __name__=='__main__':print(json.dumps(run(),indent=2,allow_nan=False))
