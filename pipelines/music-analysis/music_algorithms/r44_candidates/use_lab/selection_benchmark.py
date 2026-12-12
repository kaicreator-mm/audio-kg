"""Same validation and output objective; eager actual renders vs lazy eligible order."""
import json,statistics,time
from collections import Counter
import selection as s
import workflows as w

def run():
    a,b=w.Lab(),w.Lab();timings={'eager':[],'lazy':[]};counts={};hashes={}
    for i in range(7):
        for name,lab,lazy in ([('eager',a,False),('lazy',b,True)] if i%2==0 else [('lazy',b,True),('eager',a,False)]):
            lab.rows.clear();lab.elapsed.clear();t=time.perf_counter();rows=[s.repair(lab,j,lazy=lazy) for j in range(4)];timings[name].append(time.perf_counter()-t)
            counts[name]=len(lab.rows);hashes[name]=[r['output'] for r in rows]
        assert hashes['eager']==hashes['lazy']
    med={k:statistics.median(v) for k,v in timings.items()}
    return {'scope':'four fixed synthetic repair cases incl one rejection; includes validation, receipts and render; excludes one-time catalog load','trials':timings,'median_seconds':med,'speedup':med['eager']/med['lazy'],'calls_per_trial':counts,'exact_output':True,'outputs':hashes['lazy'],'selection_sha256':w.sha(s.Path(s.__file__).read_bytes())}
if __name__=='__main__':print(json.dumps(run(),indent=2,allow_nan=False))
