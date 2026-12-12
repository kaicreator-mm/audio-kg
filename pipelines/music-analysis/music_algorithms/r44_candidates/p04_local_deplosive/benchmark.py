"""Fixed source-free comparisons, no natural material; print JSON to stdout."""
import json, time, resource, sys
import numpy as np
import scipy
from scipy import signal
from local_deplosive import render,full_reference,SR,TAPS

def db(a,b):return float(20*np.log10(max(a,1e-20)/max(b,1e-20)))
def amplitude(x,f,a,b):
    return abs(np.dot(x[a:b],np.exp(-2j*np.pi*f*np.arange(a,b)/SR)))

def main():
    n=96000; t=np.arange(n)/SR; a,b=24000,48000; lo,hi=a+2400,b-2400
    h=signal.firwin(TAPS,180,fs=SR,window=('kaiser',8.0)); scale=1-10**(-12/20)
    rows=[]
    for f in (40,60,100):
        for amp in (.15,.35):
            bass=.07*np.sin(2*np.pi*f*t); burst=np.zeros(n); burst[a:b]=amp*np.sin(2*np.pi*f*t[a:b]); x=(bass+burst+.12*np.sin(2*np.pi*600*t)).astype(np.float32)
            y=render(x,[(a,b)]).audio
            glob=x-scale*signal.fftconvolve(x.astype(np.float64),h,mode='same')
            mask=np.ones(n,bool); mask[a:b]=False
            rows.append(dict(frequency_hz=f,burst_amp=amp,target_db=db(amplitude(y,f,lo,hi),amplitude(x,f,lo,hi)),protected_600hz_db=db(amplitude(y,600,lo,hi),amplitude(x,600,lo,hi)),outside_exact=bool(np.array_equal(x[mask],y[mask])),global_outside_bass_db=db(amplitude(glob,f,4800,19200),amplitude(x,f,4800,19200))))
    # Deliberately wrong annotation: genuine bass in declared span is also cut.
    x=(.3*np.sin(2*np.pi*60*t)+.12*np.sin(2*np.pi*600*t)).astype(np.float32)
    y=render(x,[(a,b)]).audio; false=db(amplitude(y,60,lo,hi),amplitude(x,60,lo,hi))
    n=480000; t=np.arange(n)/SR; x=(.2*np.sin(2*np.pi*60*t)+.1*np.sin(2*np.pi*600*t)).astype(np.float32)
    spans=[(48000,52800),(240000,244800),(432000,436800)]
    times=[[],[]]; delta=0
    for i in range(7):
        ys={}
        for k in ([0,1] if i%2==0 else [1,0]):
            start=time.perf_counter(); ys[k]=(full_reference if k==0 else render)(x,spans); times[k].append(time.perf_counter()-start)
        assert all(r.status=='RENDERED' for r in ys.values()); delta=max(delta,float(np.max(np.abs(ys[0].audio-ys[1].audio))))
    print(json.dumps(dict(runtime={'python':sys.version.split()[0],'numpy':np.__version__,'scipy':scipy.__version__},rows=rows,false_annotation_bass_db=false,benchmark={'frames':n,'event_frames':14400,'repeats':7,'full_median_s':float(np.median(times[0])),'local_median_s':float(np.median(times[1])),'max_pcm_delta':delta,'process_peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}),indent=2))
if __name__=='__main__':main()
