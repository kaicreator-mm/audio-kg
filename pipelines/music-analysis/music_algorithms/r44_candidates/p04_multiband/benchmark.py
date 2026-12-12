import json, time, statistics, resource, sys
import numpy as np
import scipy
from multiband import Band,Settings,render,gain
from baseline_preopt import render as baseline,Settings as OldSettings,Band as OldBand
from test_multiband import tone,amplitude,db

def main():
    rows=[]
    for idx,f in enumerate([150,1200,8000]):
        for level in [.2,.4]:
            x=sum(tone(h,level if h==f else .08) for h in [150,1200,8000]); b=[Band()]*3;b[idx]=Band(-24,4); s=Settings(tuple(b)); y,r=render(x,s)
            g,_=gain(x.astype(float),b[idx],s); z=x*g
            rows.append(dict(target=f,amp=level,state=r['state'],selective_db=[db(amplitude(y,h),amplitude(x,h)) for h in [150,1200,8000]],fullband_db=[db(amplitude(z,h),amplitude(x,h)) for h in [150,1200,8000]]))
    # Crossover tone is shared, not perfectly isolated; compare near boundary.
    x=tone(400,.4); y,r=render(x,Settings((Band(-24,4),Band(),Band())))
    cross=db(amplitude(y,400),amplitude(x,400))
    # A finite burst can create energy before onset with centered FIR.
    x=np.zeros(96000,np.float32); x[24000:48000]=tone(150,.9,24000); y,r=render(x,Settings((Band(-45,10),Band(),Band()),attack_ms=1,detector_ms=5))
    pre=float(np.max(abs(y[:24000])))
    x=tone(150,.4,480000)+tone(1200,.1,480000); s=Settings((Band(-24,4),Band(),Band())); old=OldSettings((OldBand(-24,4),OldBand(),OldBand()))
    timings=[[],[]]; outputs=[]
    for i in range(5):
        for j in ([0,1] if i%2==0 else [1,0]):
            t=time.perf_counter(); yy=(baseline(x,old) if j==0 else render(x,s))[0]; timings[j].append(time.perf_counter()-t)
            if i==0:outputs.append(yy)
    result=dict(runtime=[sys.version.split()[0],np.__version__,scipy.__version__],paired=rows,crossover_400hz_db=cross,burst_pre_onset_peak=pre,timing_median_seconds=[statistics.median(t) for t in timings],timings=timings,max_pcm_delta=float(np.max(abs(outputs[0]-outputs[1]))),process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(json.dumps(result,indent=2));
if __name__=='__main__':main()
