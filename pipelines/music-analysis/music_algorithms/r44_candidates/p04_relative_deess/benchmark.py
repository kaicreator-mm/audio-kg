"""Reproducible source-free paired experiment; absolute-only same-law reference."""
import json, time, resource, sys
from pathlib import Path
import numpy as np
from relative_deess import RATE,Settings,render,_split,_envelope,_smooth


def fixture(low,high,burst=False,n=96000):
    t=np.arange(n)/RATE
    envelope=np.ones(n)
    if burst:
        envelope=np.zeros(n); envelope[n//3:2*n//3]=1
    return (low*np.sin(2*np.pi*500*t)+high*envelope*np.sin(2*np.pi*6500*t)).astype(np.float32)


def absolute_only(x,s):
    z,b,_=_split(x)
    target=np.minimum(s.max_cut_db,(1-1/s.ratio)*np.maximum(_envelope(b,s)-s.absolute_db,0))
    return (z+b*(10**(-_smooth(target,s)/20)-1)).astype(np.float32)


def projection(x,hz,sl):
    i=np.arange(len(x))[sl]; y=x[sl].astype(np.float64)
    return abs(2*np.mean(y*np.exp(-2j*np.pi*hz*i/RATE)))


def change(x,y,hz,sl):
    return float(20*np.log10(projection(y,hz,sl)/projection(x,hz,sl)))


def main():
    s=Settings(); rows=[]; sl=slice(48000,86400)
    for low,high in [(0.4,.035),(.3,.04),(.25,.045),(.1,.15),(.12,.18),(.15,.25)]:
        x=fixture(low,high); y,r=render(x,s); a=absolute_only(x,s)
        rows.append(dict(low=low,high=high,receipt=r,target_db=change(x,y,6500,sl),protected_db=change(x,y,500,sl),absolute_only_target_db=change(x,a,6500,sl)))
    x=fixture(.0,.2); y,r=render(x,s)
    negative=dict(kind='sustained_high_tone_not_sibilance',gain_db=change(x,y,6500,sl),receipt=r)
    x=fixture(.08,.25,True); y,r=render(x,s); i=len(x)//3
    onset=dict(pre_onset_max_difference=float(np.max(np.abs(y[i-256:i]-x[i-256:i]))),active_gain_db=change(x,y,6500,slice(i+8000,2*i-2000)),post_release_rms_difference=float(np.sqrt(np.mean((y[2*i:2*i+2400]-x[2*i:2*i+2400])**2))))
    x=fixture(.1,.25,True,480000); times=[]
    for _ in range(5):
        t=time.perf_counter(); render(x,s); times.append(time.perf_counter()-t)
    obj=dict(rows=rows,negative=negative,onset=onset,ten_second_wall_median_s=float(np.median(times)),timings_s=times,process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,python=sys.version,numpy=np.__version__,scipy=__import__('scipy').__version__,scope='synthetic only; no natural phoneme score or performance improvement claim')
    print(json.dumps(obj,indent=2))

if __name__=='__main__': main()
