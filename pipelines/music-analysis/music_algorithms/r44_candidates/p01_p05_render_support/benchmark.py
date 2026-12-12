"""Deterministic paired synthetic experiments; no natural quality or source rights."""
import json,time,statistics,platform,resource
import numpy as np, scipy
from render_support import inverse_tremolo,smoothed_reference_eq,correlation_crossfade,linked_lookahead_limit,calibrated_baseline,_future_peak,_future_peak_reference
from test_render_support import tone,rmse,colored,shape_error,baseline_case
rows={k:[] for k in ('tremolo','reference','join','limiter','baseline')}
for f in [3,5,7]:
    truth=tone();x=(truth*(1+.3*np.sin(2*np.pi*f*np.arange(len(truth))/48000))).astype(np.float32);r=inverse_tremolo(x,f,.3);assert r.status=='RENDERED';rows['tremolo'].append(dict(rate=f,before=rmse(x,truth),after=rmse(r.audio,truth)))
for seed in [1,2,3]:
    x,y=colored(seed);r=smoothed_reference_eq(x,y);assert r.status=='RENDERED';rows['reference'].append(dict(seed=seed,before_db=shape_error(x,y),after_db=shape_error(r.audio,y)))
for f in [200,400,600]:
    x=tone(f);right=x.copy();right[:480]=x[-480:];r=correlation_crossfade(x,right);assert r.status=='RENDERED';u=np.cos(np.linspace(0,np.pi/2,480));v=np.sin(np.linspace(0,np.pi/2,480));base=x[-480:]*(u+v);rows['join'].append(dict(hz=f,naive_overlap_peak=float(np.max(np.abs(base))),corrected_overlap_peak=float(np.max(np.abs(r.audio[47520:48000]))),overlap_rmse=rmse(r.audio[47520:48000],x[-480:]),outside_exact=bool(np.array_equal(r.audio[:47520],x[:47520]) and np.array_equal(r.audio[48000:],right[480:]))))
for ceiling in [-3,-6,-9]:
    x=np.stack((tone(a=.9),tone(733,a=.3)),axis=1);r=linked_lookahead_limit(x,ceiling);assert r.status=='RENDERED';rows['limiter'].append(dict(ceiling_db=ceiling,input_peak=float(np.max(np.abs(x))),output_peak=float(np.max(np.abs(r.audio))),linked_error=float(np.max(np.abs(r.audio[:,0]*x[:,1]-r.audio[:,1]*x[:,0])))))
truth,x,s=baseline_case()
for scale in [.5,1,1.5]:
    z=(truth+(x-truth)*scale).astype(np.float32);r=calibrated_baseline(z,s);assert r.status=='RENDERED';rows['baseline'].append(dict(scale=scale,before=rmse(z,truth),after=rmse(r.audio,truth)))
z=(x*(1+.1*np.sin(2*np.pi*5*np.arange(len(x))/48000))).astype(np.float32);a=inverse_tremolo(z,5,.1);b=calibrated_baseline(a.audio,s);assert b.status=='RENDERED'
t=tone();bad=t.copy();bad[:480]=-t[-480:];ref,desired=colored(1);wrong=smoothed_reference_eq(desired,ref);p=tone(a=.1);p[24000]=.95;limited=linked_lookahead_limit(p,-6);flat=np.full(48000,.05,np.float32)
negative=dict(wrong_tremolo_rmse=rmse(inverse_tremolo(t,5,.3).audio,t),wrong_reference_shape_error_db=shape_error(wrong.audio,desired),antiphase_status=correlation_crossfade(t,bad).status,preceding_gain=float(limited.audio[23995]/p[23995]),wanted_baseline_rmse=rmse(calibrated_baseline(flat,[(0,480),(47520,48000)]).audio,flat))
p=np.random.default_rng(23).random(480000).astype(np.float32);ts=[[],[]];diff=0.
for i in range(7):
    outputs={}
    for j in ([0,1] if i%2==0 else [1,0]):
        start=time.perf_counter();outputs[j]=[_future_peak_reference,_future_peak][j](p,120);ts[j].append(time.perf_counter()-start)
    diff=max(diff,float(np.max(np.abs(outputs[0]-outputs[1]))))
rows.update(negative=negative,composition=dict(before=rmse(z,truth),after=rmse(b.audio,truth)),optimization=dict(reference_median_s=statistics.median(ts[0]),optimized_median_s=statistics.median(ts[1]),max_delta=diff,frames=len(p),window=241,trials=7),runtime=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,combined_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
print(json.dumps(rows,indent=2))
