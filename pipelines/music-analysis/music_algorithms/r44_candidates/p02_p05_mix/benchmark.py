"""Source-free reproducible paired comparisons. Run with one BLAS thread."""
import json, time, platform, resource
import numpy as np
import scipy
from scipy import signal
from test_mix import tone, noise, colored, shape, delayed, rms, hum_case
from mix import cepstral_reference_match, phase_slope_align, parallel_compress, upward_compress, local_hum, _fit_hum, _fit_hum_reference, SR

def db(a,b):return 20*np.log10(a/b)
def main():
    e={'runtime':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__},'cepstral':[],'alignment':[],'parallel':[],'upward':[],'hum':[],'negative':{}}
    for seed in (1,2,3):
        x,ref=colored(seed);r=cepstral_reference_match(x,ref);assert r.status=='RENDERED';e['cepstral'].append(dict(seed=seed,before=shape(x,ref),after=shape(r.audio,ref)))
    x,ref=colored();r=cepstral_reference_match(x,ref);e['negative']['wrong_reference_shape_error']=shape(r.audio,x)
    for d in (-17.4,3.25,40.6):
        x,ref=delayed(d=d);r=phase_slope_align(x,ref);assert r.status=='RENDERED';e['alignment'].append(dict(target=d,estimated=r.detail['delay_frames'],before=rms((x-ref)[200:-200]),after=rms((r.audio-ref)[200:-200])))
    e['negative']['unrelated_alignment']=phase_slope_align(x,noise(45)).status
    for amp in (.2,.4,.6):
        x=tone(1000,amp);a=parallel_compress(x,mix=1);b=parallel_compress(x,mix=.5);s=slice(-12000,None);e['parallel'].append(dict(amp=amp,wet_db=db(rms(a.audio[s]),rms(x[s])),parallel_db=db(rms(b.audio[s]),rms(x[s])),mix_error=float(np.max(np.abs(b.audio-(a.audio+x)/2)))))
    for amp in (.004,.01,.04):
        x=tone(1000,amp);r=upward_compress(x);e['upward'].append(dict(amp=amp,boost_db=db(rms(r.audio[-12000:]),rms(x[-12000:]))))
    x=(noise(n=48000)*.1).astype(np.float32);e['negative']['noise_boost_db']=db(rms(upward_compress(x).audio[-12000:]),rms(x[-12000:]))
    for hz in (50,55,60):
        x,c=hum_case(hz=hz);r=local_hum(x,hz);n=len(x);t=np.arange(n)/SR;f=2*np.pi*hz*t[:,None]*np.arange(1,3);basis=np.concatenate((np.sin(f),np.cos(f)),axis=1);glob=x-(1-10**(-24/20))*(basis@np.linalg.lstsq(basis,x.astype(float),rcond=None)[0]);s=slice(4800,-4800);before=rms((x-c)[s]);e['hum'].append(dict(hz=hz,before=before,global_rmse=rms((glob-c)[s]),local_rmse=rms((r.audio-c)[s]),improvement_db=db(before,rms((r.audio-c)[s]))))
    x=tone(50);e['negative']['wanted_same_frequency_cut_db']=db(rms(local_hum(x).audio[4800:-4800]),rms(x[4800:-4800]))
    x,c=hum_case();a=local_hum(x);b=parallel_compress(a.audio,threshold_db=-30);target=parallel_compress(c,threshold_db=-30);baseline=parallel_compress(x,threshold_db=-30);e['composition']={'bypass_hum_then_compress_rmse':rms((baseline.audio-target.audio)[4800:-4800]),'local_hum_then_compress_rmse':rms((b.audio-target.audio)[4800:-4800]),'min_gain':b.detail['min_gain'],'frames':len(b.audio)}
    frames=np.random.default_rng(4).normal(0,.07,(199,4800));t=np.arange(4800)/SR;f=2*np.pi*50*t[:,None]*np.arange(1,3);basis=np.concatenate((np.sin(f),np.cos(f)),axis=1); times=[[],[]]; outputs=[]
    for i in range(7):
        for j in ([0,1] if i%2==0 else [1,0]):
            fn=(_fit_hum_reference,_fit_hum)[j]; start=time.perf_counter(); z=fn(frames,basis);times[j].append(time.perf_counter()-start)
            if i==0:outputs.append(z)
    e['performance']={'frames':len(frames),'window':4800,'repetitions':7,'reference_median_s':float(np.median(times[0])),'cached_median_s':float(np.median(times[1])),'max_delta':float(np.max(np.abs(outputs[0]-outputs[1]))),'combined_peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    print(json.dumps(e,indent=2))
if __name__=='__main__':main()
