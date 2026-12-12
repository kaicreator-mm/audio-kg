"""Source-free fixed panel; broadband noise is only a breath proxy."""
import json,time,statistics,resource,sys
import numpy as np
from scipy import signal
import scipy
from breath_target import Event,render,FADE

def db(x):return float(20*np.log10(np.sqrt(np.mean(x.astype(float)**2))))
def run():
    rng=np.random.default_rng(4409); n=96000; a,b=24000,48000; e=Event(a,b,-35); rows=[]
    for level in [-45,-35,-30,-25,-20,-12]:
        x=(.1*np.sin(2*np.pi*220*np.arange(n)/48000)).astype(np.float32)
        noise=signal.sosfilt(signal.butter(2,[1000,9000],fs=48000,btype='bandpass',output='sos'),rng.normal(size=b-a))
        noise*=10**(level/20)/np.sqrt(np.mean(noise[FADE:-FADE]**2)); x[a:b]=noise.astype(np.float32)
        y,r=render(x,[e]); core=slice(a+FADE,b-FADE)
        row=dict(requested_input_dbfs=level,input_dbfs=db(x[core]),output_dbfs=db(y[core]),fixed_12db_output=db(x[core]*10**(-12/20)),cut_db=r['events'][0]['cut_db'],capped=r['events'][0]['capped'],outside_exact=bool(np.array_equal(x[:a],y[:a]) and np.array_equal(x[b:],y[b:])))
        rows.append(row)
    x=(.2*np.sin(2*np.pi*220*np.arange(n)/48000)).astype(np.float32); y,r=render(x,[e]); wrong=db(y[a+FADE:b-FADE])-db(x[a+FADE:b-FADE])
    # 10s sparse event timing. No claim about other machines or dense events.
    x=(.2*np.sin(2*np.pi*220*np.arange(480000)/48000)).astype(np.float32); es=[Event(i,i+12000,-35) for i in (24000,144000,360000)]; times=[]
    for _ in range(7):
        t=time.perf_counter(); y,r=render(x,es); times.append(time.perf_counter()-t)
    return dict(runtime=dict(python=sys.version.split()[0],numpy=np.__version__,scipy=scipy.__version__),rows=rows,wrong_span_tone_db=wrong,median_10s_seconds=statistics.median(times),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,scope='synthetic only; central pooled RMS, not perceptual or isolated breath level')
if __name__=='__main__':print(json.dumps(run(),indent=2))
