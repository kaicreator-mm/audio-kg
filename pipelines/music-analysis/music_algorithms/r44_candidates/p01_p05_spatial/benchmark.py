"""Synthetic paired evidence; write only in disposable replay copy."""
import json,time,resource,platform
from pathlib import Path
import numpy as np
import scipy
from spatial import *
from spatial import _ms_block_gain
from baseline_preopt import ms_block_gain_scalar
from test_spatial import tone,amp

def rmse(x,y):return float(np.sqrt(np.mean((x.astype(float)-y.astype(float))**2)))
def db(a,b):return float(20*np.log10(max(a,1e-20)/max(b,1e-20)))
def rms(x):return float(np.sqrt(np.mean(x.astype(float)**2)))
def run():
    d={k:[] for k in ('cepstrum','harmonic','allpass','envelope','pan','polarity','shelf','ms','covariance','median')};negative={};rng=np.random.default_rng(27)
    for f in (120,180,240):
        x=sum(tone(f*k,a=.2/k) for k in range(1,7));r=cepstral_f0(x);d['cepstrum'].append(dict(f0=f,estimate=r.detail['f0_hz'],status=r.status,pcm_exact=bool(np.array_equal(x,r.audio))))
    negative['cepstrum_sparse']=cepstral_f0(tone()).status
    # All represented partials even relative to a nominal 120 Hz fundamental.
    x=sum(tone(240*k,a=.2/k) for k in range(1,7));negative['missing_odd_partials']=cepstral_f0(x).detail
    for f in (120,180,240):
        x=tone(f)+tone(2*f,a=.1)+tone(3*f,a=.05);r=harmonic_gain(x,f,[-6,3,0]);d['harmonic'].append(dict(f0=f,status=r.status,measured_db=[db(amp(r.audio,f*k),amp(x,f*k)) for k in (1,2,3)]))
    x=tone();x[24000:]*=-1;negative['unstable_harmonic']=harmonic_gain(x,220,[-6]).status
    for f in (100,1000,8000):
        x=tone(f);r=allpass_delay(x,.5);z=lambda a:np.dot(a[4800:],np.exp(-2j*np.pi*f*np.arange(len(a)-4800)/48000));d['allpass'].append(dict(f=f,measured_delay_frames=float(-np.angle(z(r.audio)/z(x))*48000/(2*np.pi*f)),amplitude_change_db=db(amp(r.audio[4800:],f),amp(x[4800:],f))))
    x=tone(500)*np.repeat(rng.uniform(.1,1,100),480);x=x.astype(np.float32)
    for k in (-5,3,12):
        y=np.roll(x,k*480);y[:k*480]=0 if k>0 else y[:k*480];
        if k<0:y[k*480:]=0
        r=envelope_lag(y,x);d['envelope'].append(dict(expected=k*480,status=r.status,detail=r.detail))
    negative['flat_envelope']=envelope_lag(tone(500),tone(500)).status
    x=tone()
    for p in (-1,0,1):
        r=equal_power_pan(x,p);d['pan'].append(dict(pan=p,power_max_error=float(np.max(np.abs(np.sum(r.audio**2,axis=1)-x*x))),channel_rms=[rms(r.audio[:,i]) for i in (0,1)]))
    negative['center_mono_sum_gain_db']=db(rms(equal_power_pan(x,0).audio.sum(axis=1)),rms(x))
    for f in (120,220,440):
        m=tone(f);x=np.column_stack((m,-m));r=invert_polarity(x);d['polarity'].append(dict(f=f,mono_before=rms(x.mean(axis=1)),mono_after=rms(r.audio.mean(axis=1)),roundtrip_exact=bool(np.array_equal(invert_polarity(r.audio).audio,x))))
    negative['wrong_polarity_mono_rms']=rms(invert_polarity(np.column_stack((m,m))).audio.mean(axis=1))
    for g in (-3,-6,-12):
        x=tone(100)+tone(8000);r=complementary_shelf(x,500,g,'low');d['shelf'].append(dict(target_db=g,low_db=db(amp(r.audio[4800:],100),amp(x[4800:],100)),high_db=db(amp(r.audio[4800:],8000),amp(x[4800:],8000))))
    for a in (.2,.3,.4):
        m=tone(200,a=a);s=tone(1000,a=.05);x=np.column_stack((m+s,m-s));r=mid_side_compress(x,mid_threshold_db=-24);d['ms'].append(dict(input_mid=a,mid_db=db(rms(r.audio.mean(axis=1)),rms(m)),side_db=db(rms((r.audio[:,0]-r.audio[:,1])*.5),rms(s)),status=r.status))
    for a in (.05,.1,.2):
        m=tone();n=tone(700,a=a);clean=np.column_stack((m,m));noise=np.column_stack((n,-n));x=clean+noise;r=stereo_covariance_denoise(x,noise);d['covariance'].append(dict(noise_amplitude=a,bypass_rmse=rmse(x,clean),processed_rmse=rmse(r.audio,clean),status=r.status))
    negative['contaminated_reference_output_rms']=rms(stereo_covariance_denoise(clean,clean).audio)
    for f in (100,200,300):
        x=tone(f);y=x.copy();y[24000]=.8;r=explicit_median_click(y,[(24000,24001)]);d['median'].append(dict(f=f,bypass_error=float(abs(y[24000]-x[24000])),processed_error=float(abs(r.audio[24000]-x[24000])),outside_exact=bool(np.array_equal(y[:24000],r.audio[:24000]) and np.array_equal(y[24001:],r.audio[24001:])),status=r.status))
    negative['median_high_frequency_refusal']=explicit_median_click(tone(8000),[(24000,24001)]).status
    x=tone(100);negative['wrong_mask_change']=float(np.max(np.abs(explicit_median_click(x,[(24012,24015)]).audio-x)))
    truth=mid_side_compress(clean,mid_threshold_db=-24);direct=mid_side_compress(clean+noise,mid_threshold_db=-24);stage=stereo_covariance_denoise(clean+noise,noise);out=mid_side_compress(stage.audio,mid_threshold_db=-24);d['composition']=dict(bypass_rmse=rmse(direct.audio,truth.audio),processed_rmse=rmse(out.audio,truth.audio),frames=len(out.audio),stages=[stage.status,out.status],gain=out.detail['minimum_gain'])
    ms=rng.uniform(-.5,.5,(480000,2));th=np.array([-18,-24]);times=[[],[]];a=ms_block_gain_scalar(ms,th,3);b=_ms_block_gain(ms,th,3)
    for i in range(7):
        for j in (range(2) if i%2==0 else (1,0)):
            f=(ms_block_gain_scalar,_ms_block_gain)[j];start=time.perf_counter();f(ms,th,3);times[j].append(time.perf_counter()-start)
    d['optimization']=dict(frames=len(ms),block=480,median_seconds=[float(np.median(t)) for t in times],trials=times,max_delta=float(np.max(np.abs(a[0]-b[0]))),gain_max_delta=float(np.max(np.abs(a[1]-b[1]))),scope='block gain kernel only')
    d['negative']=negative;d['runtime']=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    Path('evidence.json').write_text(json.dumps(d,indent=2)+'\n');print(json.dumps(d,indent=2))
if __name__=='__main__':run()
