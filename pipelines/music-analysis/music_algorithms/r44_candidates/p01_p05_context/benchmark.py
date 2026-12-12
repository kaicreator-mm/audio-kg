"""Reproducible source-free paired fixtures; never a natural-quality score."""
import json,time,statistics,resource,platform
import scipy
from test_context import *
from context import _dtw
from baseline_preopt import dtw_baseline

def main():
    x=tone();out={k:[] for k in ['drift','dtw','gain','gap','denoise']};out['negative']={}
    for s in [-40,20,60]:
        t,f,c=track(s);r=pitch_drift(x,t,f,c);out['drift'].append(dict(target=s,estimate=r.detail['slope_cents_per_second'],exact_pcm=bool(np.array_equal(x,r.audio))))
    for exponent in [.7,1.2,1.5]:
        t=np.linspace(0,1,60);a=np.column_stack([.8*np.sin(7*t),.8*np.cos(11*t)]);q=t**exponent;b=np.column_stack([.8*np.sin(7*q),.8*np.cos(11*q)]);r=envelope_dtw(x,a,b,band=16);out['dtw'].append(dict(exponent=exponent,status=r.status,diagonal_cost=float(np.mean(np.sum((a-b)**2,axis=1))),path_cost=r.detail.get('mean_cost')))
    for gains in [[-6,0,-3],[0,-9,0],[3,-3,2]]:
        r=gain_automation(x,[0,48000,95999],gains);expected=x*10**(np.interp(np.arange(len(x)),[0,48000,95999],gains)/20);out['gain'].append(dict(gain_db=gains,max_error=float(np.max(np.abs(r.audio-expected)))))
    for freq in [120,240,480]:
        c=tone(freq)+tone(2*freq,a=.07);y=c.copy();y[24000:24320]=0;r=donor_gap(y,24000,24320,48000);out['gap'].append(dict(hz=freq,status=r.status,before=rms(y-c),after=rms(r.audio-c),outside_exact=bool(np.array_equal(r.audio[:24000],y[:24000]) and np.array_equal(r.audio[24320:],y[24320:]))))
    for s in [3,4,5]:
        y,c=noisy(s);r=quantile_denoise(y);a=rms(y-c);b=rms(r.audio-c);out['denoise'].append(dict(seed=s,before=a,after=b,improvement_db=20*np.log10(a/b)))
    t,f,c=track(-40);out['negative']['unrelated_track_slope']=pitch_drift(x,t,f,c).detail['slope_cents_per_second'];a,b=features();out['negative']['unrelated_features']=envelope_dtw(x,a,-b,max_mean_cost=.01).status
    y,c=gapcase();c[24000:24320]+=tone(1100,n=320,a=.1);r=donor_gap(y,24000,24320,48000);out['negative']['hidden_content_rmse']=rms(r.audio[24000:24320]-c[24000:24320]);out['negative']['continuous_tone_cut_db']=20*np.log10(rms(quantile_denoise(x).audio)/rms(x));out['negative']['gain_overflow']=gain_automation(tone(a=.9),[0,95999],[6,6]).status
    y,c=gapcase();r=donor_gap(y,24000,24320,48000);q=gain_automation(r.audio,[0,95999],[-3,-3]);truth=c*10**(-3/20);out['composition']=dict(before=rms(y*10**(-3/20)-truth),after=rms(q.audio-truth),frames=len(q.audio))
    rng=np.random.default_rng(26);a=rng.normal(size=(256,4));b=rng.normal(size=(256,4));times=[[],[]];same=True
    for i in range(7):
        vals={}
        for j in ([0,1] if i%2==0 else [1,0]):
            start=time.perf_counter();vals[j]=[dtw_baseline,_dtw][j](a,b,32,.01);times[j].append(time.perf_counter()-start)
        same &= vals[0]==vals[1]
    out['optimization']=dict(geometry=[256,256,4,32],baseline_seconds=statistics.median(times[0]),optimized_seconds=statistics.median(times[1]),exact=same,scope='DTW path kernel only',trials=7)
    out['runtime']=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(json.dumps(out,indent=2))
if __name__=='__main__':main()
