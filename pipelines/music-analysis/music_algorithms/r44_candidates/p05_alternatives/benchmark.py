"""Fixed synthetic fixtures; print evidence without overwriting historical files."""
import json,time,sys,resource
import numpy as np,scipy
from alternatives import *
from baseline_preopt import uncached_declip
N=48000; t=np.arange(N)/SR

def tone(f,amp=.3,phase=0,t=t): return (amp*np.sin(2*np.pi*f*t+phase)).astype('f')
def mse(a,b): return float(np.mean((a.astype(float)-b)**2))
def improve(y,r,x): return float(10*np.log10(mse(y,x)/mse(r,x)))
def main():
    rows={k:[] for k in ('detect','gate','declip','declick','spectral')}
    for f in (300,600,900):
        x=tone(f); y=x.copy(); y[12001]+=.5; y[24001]-=.5
        rows['detect'].append(dict(f=f,expected=[12001,24001],found=click_innovations(y).tolist(),clean=click_innovations(x).tolist()))
        x=tone(f,.81,.13); y=np.clip(x,-.8,.8); r=local_quadratic_declip(y); assert r.status=='RENDERED'
        rows['declip'].append(dict(f=f,mse_before=mse(y,x),mse_after=mse(r.audio,x),improvement_db=improve(y,r.audio,x),outside_exact=bool(np.array_equal(r.audio[np.abs(y)<.8],y[np.abs(y)<.8]))))
    for seed in (1,2,3):
        x=tone(440,.25); x[:12000]=0; y=(x+np.random.default_rng(seed).normal(0,.04,N)).astype('f'); r=noise_profile_gate(y,0,12000); assert r.status=='RENDERED'
        rows['gate'].append(dict(seed=seed,improvement_db=improve(y,r.audio,x)))
    for f in (220,440,880):
        x=tone(f); y=x.copy(); y[24000:24008]=.8; r=hermite_declick(y,[(24000,24008)]); assert r.status=='RENDERED'
        z=y.copy(); z[24000:24008]=np.linspace(y[23999],y[24008],10)[1:-1]
        rows['declick'].append(dict(f=f,mse_before=mse(y,x),mse_after=mse(r.audio,x),linear_mse=mse(z,x),improvement_db=improve(y,r.audio,x),outside_exact=bool(np.array_equal(r.audio[:24000],y[:24000]) and np.array_equal(r.audio[24008:],y[24008:]))))
    for b in (16,24,32):
        x=tone(b*SR/1024,.25); y=x.copy(); y[256*50:256*54]=0; r=ar_spectral_inpaint(y,b-2,b+3,48,57); assert r.status=='RENDERED'
        rows['spectral'].append(dict(bin=b,improvement_db=improve(y,r.audio,x),outside_exact=bool(np.array_equal(r.audio[:48*256-512],y[:48*256-512]) and np.array_equal(r.audio[56*256+512:],y[56*256+512:]))))
    x=tone(440); r=noise_profile_gate(x,0,12000); negative={'contaminated_noise_span_mse':mse(r.audio,x)}
    x[20000]=.8; negative['intentional_impulse_hits']=click_innovations(x).tolist()
    x=np.clip(tone(300,.95),-.8,.8); negative['heavy_clip_status']=local_quadratic_declip(x).reason
    x=tone(1000); r=hermite_declick(x,[(12000,12032)]); negative['wrong_clean_span_local_mse']=mse(r.audio[12000:12032],x[12000:12032])
    x=(.08*np.random.default_rng(4).normal(size=N)).astype('f'); negative['ar_noise_status']=ar_spectral_inpaint(x,20,25,48,57).reason
    x=np.clip(tone(150,.81,.13,np.arange(480000)/SR),-.8,.8); a=local_quadratic_declip(x); b=uncached_declip(x); assert a.status==b.status=='RENDERED'; assert np.array_equal(a.audio,b.audio)
    timings=[[],[]]
    for i in range(5):
        for j in ([0,1] if i%2==0 else [1,0]):
            fn=(uncached_declip,local_quadratic_declip)[j]; start=time.perf_counter(); r=fn(x); timings[j].append(time.perf_counter()-start); assert r.status=='RENDERED' and np.array_equal(r.audio,a.audio)
    print(json.dumps(dict(scope='synthetic-only',runtime=dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__),rows=rows,negative=negative,optimization=dict(fixture='10s 150Hz .81 amplitude clipped .8',uncached_seconds=timings[0],cached_seconds=timings[1],medians=[float(np.median(z)) for z in timings],max_pcm_delta=float(np.max(np.abs(a.audio-b.audio))),process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)),indent=2))
if __name__=='__main__': main()
