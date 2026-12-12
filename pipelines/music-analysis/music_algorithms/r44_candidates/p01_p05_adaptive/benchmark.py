"""Synthetic paired observations, not actual-song quality or production acceptance."""
import json,time,resource,sys
from pathlib import Path
import scipy
from test_adaptive import tone,rms,freq
from adaptive import *
from adaptive import _block_rms,_block_rms_reference

def amp(x,f):
    t=np.arange(len(x))/SR
    return float(abs(np.dot(x,np.exp(-2j*np.pi*f*t)))*2/len(x))
def db(a,b):return float(20*np.log10(max(a,1e-15)/max(b,1e-15)))
def main():
    e={'runtime':{'python':sys.version.split()[0],'numpy':np.__version__,'scipy':scipy.__version__},'vibrato':[],'drift':[],'width':[],'gate':[],'wavelet':[],'negative':{}}
    x=tone();t=np.arange(200)/100
    for rate,depth in [(3.5,15),(5,30),(7.5,50)]:
        f=220*2**((depth*np.sin(2*np.pi*rate*t)+10*t)/1200);r=vibrato_observe(x,f,np.ones(200));assert r.status=='OBSERVED';e['vibrato'].append({'target_rate':rate,'target_depth':depth,**r.detail,'pcm_exact':bool(np.array_equal(x,r.audio))})
    e['negative']['unrelated_waveform_track_accepted']=vibrato_observe(x,220*2**(25*np.sin(2*np.pi*4*t)/1200),np.ones(200)).status
    x=tone(1000)
    for ppm in [-2500,1250,2500]:
        r=clock_drift_resample(x,ppm);assert r.status=='RENDERED';e['drift'].append({'ppm':ppm,'frames':len(r.audio),'target_frames':round(len(x)/(1+ppm*1e-6)),'frequency':freq(r.audio),'target_frequency':1000*(1+ppm*1e-6),**r.detail})
    e['negative']['one_ppm_status']=clock_drift_resample(x,1).status
    a=tone(60);b=tone(3000);m=tone(900);x=np.column_stack((m+a+b,m-a-b)).astype(np.float32);sl=slice(4800,-4800)
    for w in [0.,.5,1.5]:
        r=bass_stereo_width(x,w);s=(r.audio[:,0]-r.audio[:,1])/2;orig=(x[:,0]-x[:,1])/2;e['width'].append({'width':w,'low_change_db':db(amp(s[sl],60),amp(orig[sl],60)),'high_change_db':db(amp(s[sl],3000),amp(orig[sl],3000)),'mid_max_error':float(np.max(abs(r.audio.mean(1)-x.mean(1))))})
    e['negative']['desired_bass_side_cut_db']=db(rms(bass_stereo_width(np.column_stack((a,-a)),0).audio[sl]),rms(a[sl]))
    for quiet in [.01,.02,.03]:
        x=np.concatenate((tone(n=24000,a=quiet),tone(n=24000,a=.3),tone(n=48000,a=quiet)));r=hysteresis_gate(x);e['gate'].append({'quiet':quiet,'tail_change_db':db(rms(r.audio[-12000:]),rms(x[-12000:])),'loud_change_db':db(rms(r.audio[36000:47000]),rms(x[36000:47000])),**r.detail})
    e['negative']['wanted_quiet_cut_db']=db(rms(hysteresis_gate(tone(a=.02)).audio),rms(tone(a=.02)))
    for seed in [12,13,14]:
        x=tone(150);n=np.random.default_rng(seed).normal(0,.06,len(x)).astype(np.float32);r=wavelet_shrink(x+n,n);e['wavelet'].append({'seed':seed,'input_rmse':rms(n),'output_rmse':rms(r.audio-x),'error_improvement_db':db(rms(n),rms(r.audio-x))})
    x=tone(6000);e['negative']['contaminated_reference_rmse']=rms(wavelet_shrink(x,x,2).audio-x)
    x=tone(150);n=np.random.default_rng(3).normal(0,.04,len(x)).astype(np.float32);a=wavelet_shrink(x+n,n);b=clock_drift_resample(a.audio,2500);e['composition']={'status':b.status,'frames':len(b.audio),'target_frames':round(len(x)/1.0025),'frequency':freq(b.audio),'target_frequency':150.375,'pre_resample_rmse':rms(a.audio-x),'input_rmse':rms(n)}
    x=tone(n=480000); times=[[],[]];out=[]
    for i in range(7):
        for j in ([0,1] if i%2==0 else [1,0]):
            f=[_block_rms_reference,_block_rms][j];start=time.perf_counter();v=f(x,240);times[j].append(time.perf_counter()-start)
            if i==0:out.append(v)
    e['optimization']={'reference_median_s':float(np.median(times[0])),'batched_median_s':float(np.median(times[1])),'max_delta':float(np.max(abs(out[0]-out[1]))),'trials':times,'frames':len(x),'block':240,'scope':'RMS kernel only'}
    e['benchmark_peak_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    Path('evidence.json').write_text(json.dumps(e,indent=2)+'\n');print(json.dumps(e,indent=2))
if __name__=='__main__':main()
