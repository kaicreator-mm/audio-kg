"""Fixed synthetic paired panel and interleaved performance diagnostic."""
import json, platform, resource, time
import numpy as np
import scipy
from reference_timbre import render
from baseline_preopt import render as baseline
from test_reference_timbre import harmonic,score

def main():
    rows=[]
    for f0,rf0 in [(160,160),(200,200),(240,240),(160,200),(200,160),(240,200)]:
        for tilt in [-6,6]:
            x=harmonic(f0,tilt); ref=harmonic(rf0,0)
            y=render(x,ref,f0,rf0)
            assert y.status=='RENDERED'
            rows.append(dict(f0=f0,reference_f0=rf0,tilt=tilt,bypass_rmse_db=score(x,f0,0),candidate_rmse_db=score(y.audio,f0,0)))
    x=harmonic(200,18); r=render(x,harmonic(),200,200)
    extreme=dict(status=r.status,bypass_rmse_db=score(x,200,0),candidate_rmse_db=score(r.audio,200,0))
    # Same nominal F0 but differing local timbres: global fit cannot assure per-span restoration.
    x=np.r_[harmonic(200,-6),harmonic(200,6)]; r=render(x,harmonic(),200,200)
    mixed=dict(status=r.status,bypass_half_rmse_db=[score(x[:48000],200,0),score(x[48000:],200,0)],candidate_half_rmse_db=[score(r.audio[:48000],200,0),score(r.audio[48000:],200,0)])
    x=harmonic(200,6,seconds=10); ref=harmonic(160,0,seconds=10)
    timings={'baseline':[],'candidate':[]}; delta=[]
    for j in range(5):
        outputs={}
        for name,fn in ([('baseline',baseline),('candidate',render)] if j%2==0 else [('candidate',render),('baseline',baseline)]):
            t=time.perf_counter(); outputs[name]=fn(x,ref,200,160); timings[name].append(time.perf_counter()-t)
        assert outputs['baseline'].status==outputs['candidate'].status=='RENDERED'
        delta.append(float(np.max(np.abs(outputs['baseline'].audio-outputs['candidate'].audio))))
    out=dict(runtime={'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__},rows=rows,extreme=extreme,mixed=mixed,timing_seconds=timings,median_seconds={k:float(np.median(v)) for k,v in timings.items()},max_pcm_delta=max(delta),process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,qualification='SYNTHETIC_ONLY',notes='Known harmonic generator truth; same-source bypass; no natural or historical LPC comparator; relative shape metric ignores global gain.')
    print(json.dumps(out,indent=2))
if __name__=='__main__': main()
