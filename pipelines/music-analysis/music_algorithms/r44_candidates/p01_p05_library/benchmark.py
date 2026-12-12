"""Deterministic source-free evaluation. Evaluation alignment never modifies output."""
import json,resource,sys,time,platform
import numpy as np
import scipy
from scipy import signal,fft
import library as a
from test_library import tone,mag,freq,rmse,aligned_rmse,noise_fixture

def meta(r):
    return dict(status=r.status,reason=r.reason,frames=len(r.audio),detail=r.detail)
def require(r,status='RENDERED'):
    assert r.status==status,(r.status,r.reason,r.detail)
    return r

def measure(x,y,r):
    require(r);align,lag=aligned_rmse(r.audio,x);n=min(len(r.audio)-max(lag,0),len(x)-max(-lag,0));b=min(2048,n//5);t=max(-lag,0)+b;matched=rmse(y[t:t+n-2*b],x[t:t+n-2*b]);return {**meta(r),'input_matched_interior_rmse':matched,'input_rmse':rmse(y,x),'output_unaligned_rmse':rmse(r.audio,x),'output_aligned_interior_rmse':align,'evaluation_lag_frames':lag,'pcm_changed':bool(not np.array_equal(y,r.audio))}

def main():
    rows={};neg={};n=24000
    for name,fn,parameters in [('rubberband_pitch',a.rubberband_pitch,(-200,100,250)),('rubberband_tempo',a.rubberband_tempo,(.85,1.15,1.25))]:
        rows[name]=[]
        for p in parameters:
            x=tone(n=48000);r=require(fn(x,p));expected=300*2**(p/1200) if name.endswith('pitch') else 300
            rows[name].append({**meta(r),'parameter':p,'expected_hz':expected,'measured_hz':freq(r.audio),'absolute_error_hz':abs(freq(r.audio)-expected)})
        neg[name]={'worst_frequency_error_hz':max(v['absolute_error_hz'] for v in rows[name]),'warning':'Stationary FFT-bin estimate; no phase, anchor or formant-preservation proof.'}
    for name,fn,params in [('fft_noise_reduce',a.fft_noise_reduce,(-40,12)),('wavelet_noise_reduce',a.wavelet_noise_reduce,(.035,85)),('nonlocal_noise_reduce',a.nonlocal_noise_reduce,(.1,))]:
        rows[name]=[]
        for seed in (31,32,33):
            x,y=noise_fixture(seed=seed);rows[name].append({'seed':seed,**measure(x,y,fn(y,*params))})
        x=tone(8000,amp=.025);r=fn(x,*params);neg[name]=dict(**meta(r),wanted_amplitude_ratio=mag(r.audio,8000)/mag(x,8000) if r.status=='RENDERED' else None,unaligned_rmse=rmse(r.audio,x))
    rows['ffmpeg_declick']=[];rows['ffmpeg_declip']=[]
    for f in (220,300,440):
        x=tone(f,24000,.2);y=x.copy();y[12000:12002]=.8;rows['ffmpeg_declick'].append({'frequency':f,**measure(x,y,a.ffmpeg_declick(y))})
        x=tone(f,12000,.3);y=np.clip(x,-.22,.22);rows['ffmpeg_declip'].append({'frequency':f,**measure(x,y,a.ffmpeg_declip(y))})
    x=np.zeros(24000,'f4');x[12000:12002]=.8;r=a.ffmpeg_declick(x);neg['ffmpeg_declick']={**meta(r),'intentional_impulse_input_peak':.8,'output_peak':float(np.max(abs(r.audio))),'unaligned_rmse':rmse(r.audio,x)}
    x=tone(300,12000,.22);r=a.ffmpeg_declip(x);neg['ffmpeg_declip']={**meta(r),'clean_input_rmse':rmse(r.audio,x)}
    rows['ffmpeg_sample_limit']=[];rows['ffmpeg_deess']=[];rows['ffmpeg_tilt']=[]
    for db in (-3,-6,-9):
        x=tone(300,n,.8);r=require(a.ffmpeg_sample_limit(x,db));rows['ffmpeg_sample_limit'].append({**meta(r),'ceiling_db':db,'peak':float(np.max(abs(r.audio))),'gain_db':20*np.log10(mag(r.audio,300)/mag(x,300))})
        hf={-3:6000,-6:8000,-9:10000}[db];x=tone(300,n,.1)+tone(hf,n,.3);r=require(a.ffmpeg_deess(x,.7,.5,.5));rows['ffmpeg_deess'].append({**meta(r),'input_high_hz':hf,'high_change_db':20*np.log10(mag(r.audio,hf)/mag(x,hf)),'low_change_db':20*np.log10(mag(r.audio,300)/mag(x,300))})
        x=tone(300,n,.08)+tone(8000,n,.08);r=require(a.ffmpeg_tilt(x,1500,-db));rows['ffmpeg_tilt'].append({**meta(r),'parameter_gain_db':-db,'relative_high_low_db':20*np.log10(mag(r.audio,8000)/mag(r.audio,300))})
    x=tone(300,n,.1);x[12000]=.95;r=require(a.ffmpeg_sample_limit(x,-9));neg['ffmpeg_sample_limit']={**meta(r),'near_event_change':rmse(r.audio[11760:12000],x[11760:12000]),'warning':'Sample ceiling only; no intersample proof.'}
    x=tone(8000,n,.3);r=require(a.ffmpeg_deess(x));neg['ffmpeg_deess']={**meta(r),'wanted_high_change_db':20*np.log10(mag(r.audio,8000)/mag(x,8000))}
    x=tone(300,n,.08)+tone(8000,n,.08);r=require(a.ffmpeg_tilt(x,1500,-6));neg['ffmpeg_tilt']={**meta(r),'negative_parameter_relative_high_low_db':20*np.log10(mag(r.audio,8000)/mag(r.audio,300)),'warning':'Filter gain sign is not a high-shelf gain sign.'}
    def den(f,b):
        rho=np.exp(-np.pi*b/48000);return [1,-2*rho*np.cos(2*np.pi*f/48000),rho*rho]
    rows['pole_bandwidth']=[]
    for f in (600,900,1500):
        v=np.random.default_rng(31).normal(size=n)*.0002;x=signal.lfilter([1],den(f,180),v).astype('f4');truth=signal.lfilter([1],den(f,270),v);r=require(a.pole_bandwidth(x,f,180,1.5));rows['pole_bandwidth'].append({**meta(r),'frequency':f,'input_rmse':rmse(x,truth),'output_rmse':rmse(r.audio,truth)})
    r=require(a.pole_bandwidth(x,900,180,1.5));neg['pole_bandwidth']={**meta(r),'wrong_model_rmse':rmse(r.audio,truth)}
    rows['spectral_flatness']=[];rows['subband_contrast']=[]
    for f in (300,800,3000):
        x=tone(f);z=(np.random.default_rng(f).normal(size=n)*.08).astype('f4');rows['spectral_flatness'].append({'frequency':f,'tone':meta(require(a.spectral_flatness(x),'OBSERVED')),'noise':meta(require(a.spectral_flatness(z),'OBSERVED'))});rows['subband_contrast'].append({'frequency':f,'tone':meta(require(a.subband_contrast(x),'OBSERVED')),'noise':meta(require(a.subband_contrast(z),'OBSERVED'))})
    neg['spectral_flatness']={'silence':meta(a.spectral_flatness(np.zeros(n,'f4'))),'warning':'Broadband desired music and noise can have similar flatness.'};neg['subband_contrast']={'silence':meta(a.subband_contrast(np.zeros(n,'f4'))),'warning':'Welch contrast does not determine timbre intent.'}
    rows['beat_path']=[]
    for p in (40,50,60):
        x=tone(n=96000);v=np.zeros(200);v[10::p]=1;r=require(a.beat_path(x,v,p),'OBSERVED');rows['beat_path'].append({**meta(r),'expected':[480*i for i in range(10,200,p)],'period':p})
    neg['beat_path']={'unrelated_audio_same_track':meta(require(a.beat_path(tone(700,96000),v,60),'OBSERVED')),'warning':'Caller novelty is unbound to waveform; no automatic beat truth.'}
    rows['whitened_flux']=[]
    for seed in (31,32,33):
        x=np.zeros(48000,'f4');rng=np.random.default_rng(seed);x[12000:14400]=rng.normal(size=2400)*.08;x[30000:32400]=rng.normal(size=2400)*.08;r=require(a.whitened_flux(x,.12),'OBSERVED');rows['whitened_flux'].append({**meta(r),'expected_frames':[12000,30000],'nearest_errors':[min(abs(i-j) for i in r.detail['frames']) for j in (12000,30000)]})
    x=tone(n=48000);x[12000:]*=2;neg['whitened_flux']={'level_step':meta(require(a.whitened_flux(x,.12),'OBSERVED')),'warning':'Level steps or noise bursts are not necessarily onsets.'}
    rows['stereo_rotate']=[]
    for angle in (-25,15,25):
        x=np.stack([tone(300),tone(500)],axis=1);r=require(a.stereo_rotate(x,angle));rows['stereo_rotate'].append({**meta(r),'angle':angle,'max_power_error':float(np.max(abs(np.sum(x.astype(float)**2,axis=1)-np.sum(r.audio.astype(float)**2,axis=1)))),'roundtrip_rmse':rmse(require(a.stereo_rotate(r.audio,-angle)).audio,x)})
    x=np.stack([tone(),tone()],axis=1);r=require(a.stereo_rotate(x,30));neg['stereo_rotate']={'mono_sum_change_db':20*np.log10(np.linalg.norm(r.audio.astype(float).sum(axis=1))/np.linalg.norm(x.astype(float).sum(axis=1))),'warning':'Power preservation does not preserve mono sum or image.'}
    rows['interpolated_peak']=[]
    for k in (4,8,16):
        x=(.8*np.sin(np.pi/2*np.arange(n)+np.pi/4)).astype('f4');rows['interpolated_peak'].append(meta(require(a.interpolated_peak(x,k),'OBSERVED')))
    x=np.full(n,.5,'f4');neg['interpolated_peak']={'constant_edge_result':meta(require(a.interpolated_peak(x,8),'OBSERVED')),'warning':'Zero-extension edge overshoot and finite-grid interpolation are not true-peak certification.'}
    rows['band_expander']=[]
    for f in (6000,8000,10000):
        x=tone(100,amp=.15)+tone(f,amp=.008);r=require(a.band_expander(x,3500,-30,2));rows['band_expander'].append({**meta(r),'frequency':f,'high_change_db':20*np.log10(mag(r.audio,f)/mag(x,f)),'low_change_db':20*np.log10(mag(r.audio,100)/mag(x,100))})
    x=tone(8000,amp=.008);r=require(a.band_expander(x,3500,-30,2));neg['band_expander']={'wanted_high_change_db':20*np.log10(mag(r.audio,8000)/mag(x,8000)),'warning':'Cannot distinguish wanted quiet treble.'}
    rows['reference_coherence']=[]
    for seed in (31,32,33):
        rng=np.random.default_rng(seed);x=(rng.normal(size=n)*.08).astype('f4');other=(rng.normal(size=n)*.08).astype('f4');rows['reference_coherence'].append({'seed':seed,'matched':meta(require(a.reference_coherence(x,x),'OBSERVED')),'unrelated':meta(require(a.reference_coherence(x,other),'OBSERVED'))})
    neg['reference_coherence']={'silence':meta(a.reference_coherence(x,np.zeros_like(x))),'warning':'Coherence cannot decide which signal is desired.'}
    rows['pchip_gap']=[]
    for gap in (4,8,16):
        x=tone(150);y=x.copy();s=12010;e=s+gap;y[s:e]=0;r=require(a.pchip_gap(y,s,e));rows['pchip_gap'].append({**meta(r),'input_local_rmse':rmse(y[s:e],x[s:e]),'output_local_rmse':rmse(r.audio[s:e],x[s:e]),'outside_exact':bool(np.array_equal(r.audio[:s],y[:s]) and np.array_equal(r.audio[e:],y[e:]))})
    x=tone(8000);y=x.copy();y[12010:12026]=0;r=require(a.pchip_gap(y,12010,12026));neg['pchip_gap']={'input_local_rmse':rmse(y[12010:12026],x[12010:12026]),'output_local_rmse':rmse(r.audio[12010:12026],x[12010:12026]),'warning':'Monotonic interpolation cannot infer fast oscillatory hidden content.'}
    x=tone(150,amp=.7);y=x.copy();y[12010:12018]=0;fixed=require(a.pchip_gap(y,12010,12018));r=require(a.ffmpeg_sample_limit(fixed.audio,-6));baseline=require(a.ffmpeg_sample_limit(y,-6));truth=require(a.ffmpeg_sample_limit(x,-6));comp={'input_limiter_only_rmse':rmse(baseline.audio,truth.audio),'composed_rmse':rmse(r.audio,truth.audio),'frames':len(r.audio),'peak':float(np.max(abs(r.audio))),'repair_changed':bool(not np.array_equal(fixed.audio,y)),'limiter_changed':bool(not np.array_equal(r.audio,fixed.audio))}
    x=(np.random.default_rng(31).normal(size=480013)*.08).astype('f4')
    def whole():return abs(fft.rfft(np.lib.stride_tricks.sliding_window_view(x,1024)[::240]*np.hanning(1024),axis=1))
    before=whole();after=a._window_spectra(x);assert np.array_equal(before,after);samples=[[],[]]
    for i in range(7):
        for j in ((0,1) if i%2==0 else (1,0)):
            f=(whole,lambda:a._window_spectra(x))[j];t=time.perf_counter();f();samples[j].append(time.perf_counter()-t)
    opt={'frames':len(before),'batch_frames':64,'max_delta':float(np.max(abs(before-after))),'whole_seconds':samples[0],'batch_seconds':samples[1],'median_whole_seconds':float(np.median(samples[0])),'median_batch_seconds':float(np.median(samples[1])),'speedup':float(np.median(samples[0])/np.median(samples[1])),'scope':'FFT magnitude kernel only; final magnitude matrix still whole-span, no RSS reduction claim'}
    assert len(rows)==len(neg)==20
    data={'scope':'SOURCE_FREE_SYNTHETIC_ONLY','runtime':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'ffmpeg':a.FFMPEG_VERSION,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},'rows':rows,'negative':neg,'composition':comp,'optimization':opt}
    print(json.dumps(data,indent=2,allow_nan=False))
if __name__=='__main__':main()
