"""Same two gain-budget requests with separate or shared preprocessing."""
import json,statistics,time
import numpy as np
import quality as q
import workflows as w

def run():
    f=500.;lead=w.tone(f,.32).astype('f4');bg=(w.tone(f,.22)+w.tone(3000,.2)).astype('f4');band=(475.,525.)
    def eager():return {k:q.mix_budget(lead,bg,band,min_lead=floor) for k,floor in [('fixed',1.),('bounded',.95)]}
    def shared():return q.mix_budget_pair(lead,bg,band)
    def fingerprint(r):return {k:[w.fp(v[0]),v[1]] for k,v in r.items()}
    ref=fingerprint(eager());assert ref==fingerprint(shared());times={'separate':[],'shared':[]}
    for i in range(7):
        routes=[('separate',eager),('shared',shared)];routes=routes if i%2==0 else routes[::-1]
        for k,fn in routes:
            t=time.perf_counter();r=fn();times[k].append(time.perf_counter()-t);assert fingerprint(r)==ref
    med={k:statistics.median(v) for k,v in times.items()}
    return {'scope':'two solver requests including FFT, interpolation, LP, final meter and receipts; excludes downstream quantization, disk IO and initial imports','frames':len(lead),'trials':times,'median_seconds':med,'speedup':med['separate']/med['shared'],'exact_output_and_receipt':True,'preprocessing_calls':[2,1],'source_sha256':w.sha(q.Path(q.__file__).read_bytes()),'output':ref}
if __name__=='__main__':print(json.dumps(run(),indent=2,allow_nan=False))
