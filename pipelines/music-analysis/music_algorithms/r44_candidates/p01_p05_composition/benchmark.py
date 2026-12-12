import json,time,resource,sys
import numpy as np
from scipy import signal
from composition import *
from test_composition import tone,freq,mse

def gain_error(a,b): return 10*np.log10(max(a,1e-30)/max(b,1e-30))
def bench():
    out={}; rows=[]
    for f in (110,220,330):
        for c in (-200,200):
            x=tone(f)+tone(2*f,a=.06); r=harmonic_pitch(x,f,c); rows.append(dict(f=f,cents=c,status=r.status,error_cents=float(1200*np.log2(freq(r.audio)/(f*2**(c/1200)))),length_delta=len(r.audio)-len(x)))
    out['harmonic_pitch']=rows
    out['harmonic_am']=harmonic_pitch(tone()*np.linspace(.1,1,48000,dtype=np.float32),220,100).reason
    rows=[]
    for seed in (4,5,6):
        n=np.random.default_rng(seed).normal(0,.06,96000); lo=signal.sosfilt(signal.butter(2,1000,fs=SR,output='sos'),n); hi=signal.sosfilt(signal.butter(2,2500,btype='highpass',fs=SR,output='sos'),n); x=(lo+hi).astype(np.float32); ref=np.r_[lo[:48000]+.4*hi[:48000],.4*lo[48000:]+hi[48000:]].astype(np.float32); r=aligned_timbre(x,ref); wrong=aligned_timbre(x,ref[::-1].copy()); rows.append(dict(seed=seed,status=r.status,bypass_mse=mse(x,ref),render_mse=mse(r.audio,ref),wrong_ref_mse=mse(wrong.audio,ref),improvement_db=gain_error(mse(x,ref),mse(r.audio,ref))))
    out['aligned_timbre']=rows
    a=tone(n=18000); b=tone(330,n=18000); x=np.r_[a,np.zeros(12000,np.float32),b]; rows=[]
    for n in (6000,12000,18000):
        r=redistribute_silence(x,[(18000,30000,n)]); rows.append(dict(new_silence=n,frames=len(r.audio),status=r.status,active_exact=bool(np.array_equal(r.audio[:18000],a) and np.array_equal(r.audio[-18000:],b))))
    out['silence']=rows
    rows=[]
    for f in (12000,16000,18000):
        t=np.arange(48000)/SR; x=(.99*np.sin(2*np.pi*f*t+np.pi/4)).astype(np.float32)
        for db in (-2.,-4.):
            cap=10**(db/20); r=uniform_peak_cap(x,db); meter=lambda v:float(np.max(np.abs(signal.resample_poly(v.astype(float),16,1,window=('kaiser',12)))))
            rows.append(dict(f=f,ceiling=db,status=r.status,sample_clip_peak=meter(np.clip(x,-cap,cap)),output_peak=meter(r.audio),gain=float(np.linalg.norm(r.audio)/np.linalg.norm(x))))
    out['uniform_peak']=rows
    rows=[]
    for seed in (2,3,4):
        rng=np.random.default_rng(seed); x=tone(); n=rng.normal(0,.08,len(x)).astype(np.float32); ref=rng.normal(0,.08,len(x)).astype(np.float32); r=decision_wiener(x+n,ref); bad=decision_wiener(x+n,x+ref); rows.append(dict(seed=seed,status=r.status,improvement_db=gain_error(mse(x+n,x),mse(r.audio,x)),contaminated_reference_mse=mse(bad.audio,x),clean_reference_mse=mse(r.audio,x)))
    out['decision_wiener']=rows
    # Same-law repeated reverse splicing is deliberately simple reference, not historic ACU.
    x=tone(n=480000); edits=[]
    for a in range(10000,470000,15000): x[a:a+1000]=0; edits.append((a,a+1000,1200))
    def repeated():
        y=x.copy()
        for a,b,n in reversed(edits): y=np.r_[y[:a],np.zeros(n,np.float32),y[b:]]
        return y
    opt=lambda:redistribute_silence(x,edits).audio
    base=[];fast=[];delta=[]
    for i in range(7):
        if i%2: t=time.perf_counter(); y=opt(); fast.append(time.perf_counter()-t); t=time.perf_counter(); z=repeated(); base.append(time.perf_counter()-t)
        else: t=time.perf_counter(); z=repeated(); base.append(time.perf_counter()-t); t=time.perf_counter(); y=opt(); fast.append(time.perf_counter()-t)
        delta.append(float(np.max(np.abs(y-z))))
    out['splice_benchmark']=dict(n=480000,edits=len(edits),baseline_seconds=base,optimized_seconds=fast,baseline_median=float(np.median(base)),optimized_median=float(np.median(fast)),max_delta=max(delta))
    out['process_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return out
if __name__=='__main__': print(json.dumps(bench(),indent=2))
