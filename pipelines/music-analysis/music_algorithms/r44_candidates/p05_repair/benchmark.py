"""Fixed synthetic pairs; evaluate against generated waveform, no source access."""
import json,time,resource,sys
import numpy as np
import scipy
from scipy import signal
from repair import *

def tone(f=750,n=48000,a=.4): return (a*np.sin(2*np.pi*f*np.arange(n)/SR)).astype(np.float32)
def mse(a,b): return float(np.mean((a.astype(float)-b)**2))
def paired(x,y,r):
    before=mse(y,x); after=mse(r.audio,x)
    return dict(status=r.status,reason=r.reason,mse_before=before,mse_after=after,improvement_db=10*np.log10(before/max(after,1e-30)))
def timed(fn):
    t=[]
    for _ in range(5):
        s=time.perf_counter();fn();t.append(time.perf_counter()-s)
    return float(np.median(t))
def main():
    rng=np.random.default_rng(1205); rows={k:[] for k in ['plateau','wiener','declip','ar','spectral']}
    for f in [375,750,1500]:
        x=tone(f,a=.77); y=np.clip(x,-.7,.7); expected=[(a,b,pol) for pol in [1,-1] for a,b in regions(y==np.float32(pol*.7)) if b-a>=3]; expected.sort(); hits=detect_plateaus(y,.7)
        rows['plateau'].append(dict(f=f,expected=len(expected),found=len(hits),exact=hits==expected))
        r=declip_project(y,.7,2000); rows['declip'].append(dict(f=f,**paired(x,y,r),unchanged=bool(np.array_equal(r.audio[np.abs(y)<.7],y[np.abs(y)<.7]))))
        x=tone(f); noise=rng.normal(0,.05,len(x)).astype(np.float32); ref=rng.normal(0,.05,len(x)).astype(np.float32); y=x+noise; r=denoise_reference_wiener(y,ref); rows['wiener'].append(dict(f=f,**paired(x,y,r)))
        y=x.copy(); a=15000;b=a+24;y[a:b]=.9; r=declick_ar(y,[(a,b)]); lin=y.copy();lin[a:b]=np.linspace(y[a-1],y[b],b-a+2)[1:-1]; rows['ar'].append(dict(f=f,**paired(x,y,r),linear_mse=mse(lin,x),outside_exact=bool(np.array_equal(r.audio[:a],y[:a]) and np.array_equal(r.audio[b:],y[b:]))))
        k=round(f*1024/SR); _,_,z=signal.stft(x.astype(float),fs=SR,nperseg=1024,noverlap=768); z[k-2:k+3,60:66]=0; _,y=signal.istft(z,fs=SR,nperseg=1024,noverlap=768); y=y[:len(x)].astype(np.float32);r=spectral_inpaint(y,k-2,k+3,60,66);rows['spectral'].append(dict(f=f,**paired(x,y,r)))
    x=tone(); ref=tone(); r=denoise_reference_wiener(x,ref); negative={'flat_constant_hits':detect_plateaus(np.full(12000,.8,np.float32)), 'contaminated_reference_clean_mse':mse(r.audio,x), 'heavy_clipping_status':declip_project(np.clip(tone(a=.9),-.7,.7),.7,2000).status,'ar_noise_status':declick_ar(rng.normal(0,.05,12000).astype(np.float32),[(3000,3024)]).status}
    x=tone(773); r=spectral_inpaint(x,14,19,60,76); negative['wrong_spectral_mask_clean_mse']=mse(r.audio,x)
    x=tone(n=480000); noise=rng.normal(0,.05,len(x)).astype(np.float32); ref=rng.normal(0,.05,len(x)).astype(np.float32)
    timing={'detect_10s':timed(lambda:detect_plateaus(x)), 'wiener_10s':timed(lambda:denoise_reference_wiener(x+noise,ref)), 'ar_10s_one_span':timed(lambda:declick_ar(x,[(15000,15024)])), 'spectral_10s':timed(lambda:spectral_inpaint(x,14,19,60,66)), 'declip_1s':timed(lambda:declip_project(np.clip(tone(a=.77),-.7,.7),.7,2000))}
    import baseline_preopt as old
    x=tone(773,n=480000); times=[[],[]]; max_delta=0
    for i in range(5):
        result=[None,None]
        for j in ([0,1] if i%2==0 else [1,0]):
            t=time.perf_counter(); result[j]=[old.spectral_inpaint,spectral_inpaint][j](x,14,19,60,76); times[j].append(time.perf_counter()-t)
        max_delta=max(max_delta,float(np.max(np.abs(result[0].audio-result[1].audio))))
    optimization=dict(full_median_s=float(np.median(times[0])),local_median_s=float(np.median(times[1])),max_pcm_delta=max_delta)
    print(json.dumps(dict(optimization=optimization,python=sys.version.split()[0],numpy=np.__version__,scipy=scipy.__version__,seed=1205,rows=rows,negative=negative,timing_median_s=timing,whole_process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),indent=2))
if __name__=='__main__':main()
