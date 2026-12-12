"""Source-free matched detector comparison, not historical implementation replay."""
import json, sys, time, resource, platform
import numpy as np
import scipy
from scipy.ndimage import uniform_filter1d
from r44_peak_compressor import compress, Settings, RATE, _target, _ballistics

def rms_comparator(x,s):
    # Independent RMS detector using identical gain law, not the historical ACU.
    size=241
    det=np.sqrt(np.maximum(0,uniform_filter1d(x.astype(np.float64)**2,size=size,origin=size//2,mode='constant',cval=0)))
    g=10**(-_ballistics(_target(det,s),s)/20)
    return (x*g).astype(np.float32)
def db(x): return float(20*np.log10(max(float(x),1e-15)))
def rms(x): return np.sqrt(np.mean(x.astype(np.float64)**2))
def main():
    t=np.arange(RATE)/RATE;s=Settings(threshold_db=-18,ratio=4,knee_db=6,attack_ms=2,release_ms=80,hold_ms=5)
    x=(.05*np.sin(2*np.pi*200*t)).astype(np.float32)
    for start in (.2,.4,.6,.8):
        a=int(start*RATE); n=int(.004*RATE);x[a:a+n]+=(.8*np.sin(2*np.pi*1500*np.arange(n)/RATE)*np.hanning(n)).astype(np.float32)
    p,r=compress(x,settings=s); q=rms_comparator(x,s)
    a=int(.4*RATE); burst=slice(a,a+192); post=slice(a+480,a+2400)
    carrier=(.5*np.sin(2*np.pi*200*t)).astype(np.float32); cp,_=compress(carrier,settings=s);cq=rms_comparator(carrier,s)
    steady=slice(int(.7*RATE),None)
    # Matched duration repeated benchmarks; no external source.
    perf=[]
    for sec in (1,10,60):
        a=np.tile(x,sec);times=[]
        for _ in range(3 if sec<60 else 1):
            start=time.perf_counter(); out,_=compress(a,settings=s);times.append(time.perf_counter()-start);assert len(out)==len(a)
        perf.append({'seconds':sec,'runs':len(times),'elapsed_s':times,'median_rtf':float(np.median(times)/sec)})
    result={'runtime':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__},'burst':{'input_peak_dbfs':db(np.max(np.abs(x[burst]))),'peak_route_peak_dbfs':db(np.max(np.abs(p[burst]))),'rms_route_peak_dbfs':db(np.max(np.abs(q[burst]))),'peak_route_post_rms_gain_db':db(rms(p[post])/rms(x[post])),'rms_route_post_rms_gain_db':db(rms(q[post])/rms(x[post])),'peak_route_max_reduction_db':r['max_gain_reduction_db']},'steady_sine':{'peak_route_rms_gain_db':db(rms(cp[steady])/rms(carrier[steady])),'rms_route_rms_gain_db':db(rms(cq[steady])/rms(carrier[steady]))},'perf':perf,'process_peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'limitations':['RMS comparator is a locally constructed same-law baseline, not existing ACU replay','no natural audio or listening','no streaming or cancellation qualification','peak and RMS thresholds are not perceptually calibrated','no true peak measurement']}
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
