import json,time,statistics
import numpy as np
from scipy import signal
from lpc_transfer import render
from baseline_preopt import render as baseline
from test_lpc_transfer import pair,metric

def color(e,hz):
    a=[1,-2*.93*np.cos(2*np.pi*hz/48000),.93**2];z=signal.lfilter([1],a,e);return (.2*z/np.max(abs(z))).astype(np.float32)

def bench():
    rows=[]
    for f,g in [(700,1700),(1000,1400),(1700,700)]:
        for seed in (31,32):
            e=np.random.default_rng(seed).normal(size=96000);x=color(e,f);r=color(e,g);y=render(x,r);rows.append(dict(source_hz=f,reference_hz=g,seed=seed,before_db=metric(x,r),after_db=metric(y.audio,r),status=y.status))
    x,r=pair();limited=render(x,r,cap_db=1); mixed=np.r_[x[:48000],r[48000:]]; y=render(mixed,r)
    x10,r10=pair(480000);times=[]; old=[]; diffs=[]
    for _ in range(5):
        t=time.perf_counter();a=baseline(x10,r10);old.append(time.perf_counter()-t);t=time.perf_counter();b=render(x10,r10);times.append(time.perf_counter()-t);diffs.append(float(np.max(abs(a.audio-b.audio))))
    return dict(rows=rows,cap_1db_before=metric(x,r),cap_1db_after=metric(limited.audio,r),mixed_already_matched_second_before=metric(mixed[48000:],r[48000:]),mixed_already_matched_second_after=metric(y.audio[48000:],r[48000:]),ten_second_median_s=statistics.median(times),preopt_median_s=statistics.median(old),max_pcm_delta=max(diffs))
if __name__=='__main__':print(json.dumps(bench(),indent=2))
