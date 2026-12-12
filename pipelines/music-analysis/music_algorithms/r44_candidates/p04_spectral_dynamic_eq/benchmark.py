"""Source-free paired experiments; stdout only, preserve prior evidence."""
import json, time, platform, statistics, resource
import numpy as np
import scipy
from spectral_dynamic_eq import render, _render, Settings, RATE
from test_spectral_dynamic_eq import gain, tone


def main():
    steady=[]
    for f in (1500,3000,6000):
        for amp in (.2,.5):
            x=tone(f,amp)+tone(250,.1)
            p=Settings(center_hz=f,threshold_db=-30,ratio=2,max_cut_db=18)
            y,r=render(x,p)
            target=-(20*np.log10(amp/np.sqrt(2))+30)/2
            steady.append(dict(hz=f,amplitude=amp,state=r['status'],expected_db=target,measured_db=gain(x,y,f),protected_db=gain(x,y,250)))
    x=tone(3000,.02)+np.concatenate([np.zeros(12000),tone(3000,.5,12000),np.zeros(24000)]).astype('float32')
    y,r=render(x)
    # Same input, static -12dB EQ idealized reference on known target component only.
    static=tone(3000,.02)*10**(-12/20)+np.concatenate([np.zeros(12000),tone(3000,.5,12000)*10**(-12/20),np.zeros(24000)]).astype('float32')
    spans={'before':(8000,10000),'near_onset_pre':(11744,12000),'burst':(18000,23000),'recovery':(26000,30000),'late':(43000,47000)}
    burst={k:{'dynamic_db':gain(x,y,3000,*v),'static_ideal_db':gain(x,static,3000,*v)} for k,v in spans.items()}
    # An explicit phase-cancellation counterexample search is not part of quality claims.
    x=tone(3000,.3,480000)+tone(500,.12,480000)
    timings={1:[],64:[]}; diff=0.
    for i in range(5):
        out={}
        for block in ([1,64] if i%2==0 else [64,1]):
            start=time.perf_counter(); out[block],_= _render(x,Settings(),RATE,block); timings[block].append(time.perf_counter()-start)
        diff=max(diff,float(np.max(abs(out[1]-out[64]))))
    print(json.dumps(dict(runtime={'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'gpu':0},steady=steady,burst=burst,timing_s={str(k):{'runs':v,'median':statistics.median(v)} for k,v in timings.items()},max_pcm_delta=diff,process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,quality='NOT_ASSESSED',execution_authority=False),indent=2))
if __name__=='__main__':main()
