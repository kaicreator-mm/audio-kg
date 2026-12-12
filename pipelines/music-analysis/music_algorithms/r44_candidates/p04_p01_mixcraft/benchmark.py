"""Actual bounded synthetic controls, matched multi-source composition and same-law timing."""
import json, time, unittest, resource, sys, platform
import numpy as np
import scipy
import mixcraft as m
from test_mixcraft import MixTests, ROWS, NEG, N, T, tone, rmse, amp, peak, power

def main():
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(MixTests));assert r.wasSuccessful()
    assert len(ROWS)==len(NEG)==20
    paired={'gain_fit':[],'peak_budget':[],'covariance':[],'carve':[]}
    for i in range(3):
        a,b=tone(200+40*i,.12),tone(520+80*i,.15);target=((.5+.2*i)*a+(1.3-.1*i)*b).astype('f4');r=m.mix_gain_fit([a,b],target);assert r.status=='RENDERED';paired['gain_fit'].append(dict(before=rmse(a+b,target),after=rmse(r.audio,target),gains=r.detail['gains']))
        a=tone(220,.25+.05*i);b=tone(220,.6)+tone(440,.12);ceiling=.55+.03*i;r=m.priority_peak_mix(a,b,ceiling,480);assert r.status=='RENDERED';paired['peak_budget'].append(dict(before=peak(a+b),after=peak(r.audio),ceiling=ceiling,mix_reconstruction_rmse=rmse(r.audio,a.astype(float)+np.repeat(r.detail['gains'],480)[:len(a)]*b.astype(float))))
        x=np.c_[tone(200,.12),tone(400,.08)];ref=(x@np.array([[1.1+.1*i,.15], [.15,.8+.05*i]])).astype('f4');r=m.covariance_color(x,ref);assert r.status=='RENDERED';paired['covariance'].append(dict(before=rmse(x,ref),after=rmse(r.audio,ref)))
        a=tone(375,.15)+tone(3000,.12);key=tone(375,.25+.05*i);r=m.spectral_carve(a,key,2,18,1024);assert r.status=='RENDERED';paired['carve'].append(dict(key_overlap_before=amp(a,375),key_overlap_after=amp(r.audio,375),protected_before=amp(a,3000),protected_after=amp(r.audio,3000)))
    # Both routes on a generated two-note / two-source phrase. Reference is declared mix intent,
    # not a natural clean recording; compare same peak limit on raw accompaniment.
    lead=tone(375,.25);back=tone(375,.35)+tone(3000,.25);base=m.priority_peak_mix(lead,back,.45,960);carve=m.spectral_carve(back,lead,2,18,1024);out=m.priority_peak_mix(lead,carve.audio,.45,960)
    assert all(r.status=='RENDERED' for r in (base,carve,out));comp=dict(frames=N,raw_peak=peak(lead+back),baseline_peak=peak(base.audio),composition_peak=peak(out.audio),baseline_background_overlap=amp(base.audio-lead,375),composition_background_overlap=amp(out.audio-lead,375),baseline_background_nonoverlap=amp(base.audio-lead,3000),composition_background_nonoverlap=amp(out.audio-lead,3000),unprocessed_nonoverlap=amp(back,3000),scope='same sample ceiling; intentional masking/level change, not quality score')
    rng=np.random.default_rng(81);a=rng.uniform(-.35,.35,(480013,2));b=rng.uniform(-.75,.75,a.shape);k=480;c=.65
    # Bounded same-law benchmark including partial final block.
    y,g=m._peak_mix_loop(a,b,c,k);z,h=m._peak_mix_vector(a,b,c,k);assert np.array_equal(y,z) and np.array_equal(g,h)
    ts=[[],[]]
    for i in range(7):
        for j in (0,1) if i%2==0 else (1,0):
            f=(m._peak_mix_loop,m._peak_mix_vector)[j];t=time.perf_counter();f(a,b,c,k);ts[j].append(time.perf_counter()-t)
    med=[float(np.median(v)) for v in ts];opt=dict(frames=len(a),channels=2,block=k,raw_seconds=ts,median_seconds=med,speedup=med[0]/med[1],max_delta=float(np.max(abs(y-z))),gain_delta=float(np.max(abs(g-h))),scope='same-law kernel only; benchmark temporary arrays; nontrivial tail')
    data=dict(scope='offline synthetic only, quality NOT_ASSESSED',runtime=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,cpu_threads=1),rows=ROWS,negative=NEG,additional_paired=paired,composition=comp,optimization=opt,process_max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False))
if __name__=='__main__':main()
