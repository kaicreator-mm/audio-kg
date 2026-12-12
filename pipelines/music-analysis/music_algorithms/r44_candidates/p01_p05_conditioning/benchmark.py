import json,time,resource,sys,platform
import numpy as np
import scipy
from conditioning import *
def tone(f,a=.2,n=48000): return (a*np.sin(2*np.pi*f*np.arange(n)/SR)).astype(np.float32)
def db(x):return float(20*np.log10(np.sqrt(np.mean(x.astype(float)**2))+1e-30))
def run():
    out=dict(runtime=[platform.python_version(),np.__version__,scipy.__version__],scope='synthetic only')
    out['pitch']=[]
    for f in (110,220,330):
        x=tone(2*f)+tone(3*f,.1); r=harmonic_sieve(x,[f,2*f] if f<=300 else [f,f/2]); out['pitch'].append(dict(expected=f,result=r.detail,status=r.status,unchanged=np.array_equal(x,r.audio)))
    out['pitch_even_only_negative']=harmonic_sieve(tone(440)+tone(880,.1),[220,440]).detail
    out['alignment']=[]
    ref=np.random.default_rng(123).normal(0,.08,48000).astype(np.float32)
    for lag in (-120,-17,17,120):
        x=np.zeros_like(ref)
        if lag>0:x[lag:]=ref[:-lag]
        else:x[:lag]=ref[-lag:]
        r=gcc_align(x,ref); out['alignment'].append(dict(expected=lag,**r.detail,status=r.status,before_mse=float(np.mean((x[120:-120]-ref[120:-120])**2)),after_mse=float(np.mean((r.audio[120:-120]-ref[120:-120])**2))))
    out['normalization']=[]
    for a in (.05,.1,.3):
        x=tone(500,a); x[:24000]=0; r=gated_rms(x,-20); out['normalization'].append(dict(before=db(x[24000:]),after=db(r.audio[24000:]),ungated_gain=-20-db(x),**r.detail))
    out['dc']=[]
    for v in (-.15,.05,.15):
        x=tone(500)+np.float32(v);r=dc_block(x); out['dc'].append(dict(before=float(np.mean(x[24000:])),after=float(np.mean(r.audio[24000:])),ac_before=db(x[24000:]-np.mean(x[24000:])),ac_after=db(r.audio[24000:]-np.mean(r.audio[24000:]))))
    x=tone(2); out['dc_low_negative_db']=db(dc_block(x,10).audio[24000:])-db(x[24000:])
    x=ref.copy();x[1000:1100]=0;x[2000:2200]=0;out['zero_runs']=dropout_runs(x).detail
    # Optimized identical run-transition kernel versus full int8 diff materialization.
    def old(z): return np.flatnonzero(np.diff(np.r_[False,z,False].astype(np.int8)))
    new=transitions
    z=np.tile(x==0,10); assert np.array_equal(old(z),new(z)); durations=[[],[]]
    for i in range(9):
        for j in ([0,1] if i%2==0 else [1,0]):
            func=(old,new)[j];t0=time.perf_counter(); a=func(z);durations[j].append(time.perf_counter()-t0)
    out['transition_kernel']={'old_seconds':float(np.median(durations[0])),'new_seconds':float(np.median(durations[1])),'equal':True,'frames':len(z),'scope':'kernel only'}
    x=ref+np.float32(.1);r=dc_block(x);q=gated_rms(r.audio,-24);out['composition']={'before_mean':float(np.mean(x[24000:])),'after_mean':float(np.mean(q.audio[24000:])),'after_rms_db':db(q.audio),'frames':len(q.audio),'status':q.status}
    out['process_peak_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return out
if __name__=='__main__':print(json.dumps(run(),indent=2))
