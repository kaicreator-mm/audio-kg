"""Source-free paired witnesses; run in isolated folder, output JSON to stdout."""
import json,time,resource
from test_workflow import *
from workflow import _noise_profile

def rmse(x,y):return float(np.sqrt(np.mean((x.astype(float)-y.astype(float))**2)))
def db(x,y):return float(20*np.log10(max(np.sqrt(np.mean(x.astype(float)**2)),1e-30)/max(np.sqrt(np.mean(y.astype(float)**2)),1e-30)))
def old_profile(z):
    _,_,b=signal.stft(z.astype(float),fs=SR,nperseg=1024,noverlap=768,window='hann',boundary='zeros',padded=True)
    return np.mean(np.abs(b[:,2:-2])**2,axis=1)
def main():
    notes=[];bands=[];maps=[];transients=[];subtract=[]
    for seed in (12,13,14):
        x=tone();h=np.r_[np.full(40,440.),np.zeros(20),np.full(40,493.883)];r=note_runs(x,h,np.ones(100));notes.append({'spans':r.detail['spans'],'exact_pcm':bool(np.array_equal(r.audio,x))}) if seed==12 else None
        x,y=colored(seed);r=reference_band_match(x,y);bands.append({'before_db':rmse(band_shape(x),band_shape(y)),'after_db':rmse(band_shape(r.audio),band_shape(y)),'status':r.status})
        hz={12:220,13:440,14:660}[seed];x=tone(hz);r=varispeed_map(x,[(0,0),(24000,28799),(47999,47999)]);v=r.audio[4000:20000];v2=r.audio[28000:44000];maps.append({'input_hz':hz,'first_peak_hz':float(np.argmax(np.abs(np.fft.rfft(v)))*SR/len(v)),'second_peak_hz':float(np.argmax(np.abs(np.fft.rfft(v2)))*SR/len(v2)),'status':r.status,'length':len(r.audio)})
        x=tone(hz);x[:12000]=0;r=transient_shape(x,-6);transients.append({'start_cut_db':db(x[12000:12500],r.audio[12000:12500]),'steady_rms_delta_db':db(r.audio[-12000:],x[-12000:]),'prefix_exact':bool(np.array_equal(x[:12000],r.audio[:12000]))})
        clean=tone(hz);rng=np.random.default_rng(seed);n=rng.normal(0,.05,len(clean)).astype(np.float32);r=spectral_subtract(clean+n,rng.normal(0,.05,len(clean)).astype(np.float32));subtract.append({'mse_improvement_db':db(n,r.audio-clean),'status':r.status})
    x=tone();wrong=spectral_subtract(x,x);a,b=colored();wrong_band=reference_band_match(a,b);negative={'contaminated_noise_rmse':rmse(wrong.audio,x),'wrong_band_same_source_rmse':rmse(wrong_band.audio,a),'note_octave_label':note_runs(x,np.full(100,880.),np.ones(100)).detail['spans'][0]['midi'],'map_changes_pitch':maps[1], 'wanted_attack_cut_db':transients[1]['start_cut_db']}
    z=np.random.default_rng(18).normal(0,.05,480000).astype(np.float32);t0=[];t1=[];delta=[]
    for _ in range(7):
        t=time.perf_counter();a=old_profile(z);t0.append(time.perf_counter()-t);t=time.perf_counter();b=_noise_profile(z);t1.append(time.perf_counter()-t);delta.append(float(np.max(np.abs(a-b))))
    x=tone();rng=np.random.default_rng(3);n=rng.normal(0,.05,len(x)).astype(np.float32);a=spectral_subtract(x+n,n);b=transient_shape(a.audio,-3)
    composition={'status':[a.status,b.status],'frames':len(b.audio),'input_rmse':rmse(x+n,x),'output_rmse':rmse(b.audio,x)}
    print(json.dumps(dict(composition=composition,notes=notes,band_match=bands,varispeed=maps,transient=transients,subtraction=subtract,negative=negative,profile_optimization={'full_median_s':float(np.median(t0)),'chunk_median_s':float(np.median(t1)),'max_profile_delta':max(delta),'full_frames':1876,'chunk_frames':64},benchmark_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),indent=2))
if __name__=='__main__':main()
