"""Source-free paired measurements; writes evidence only in disposable working copy."""
import json,time,resource,platform
from pathlib import Path
import numpy as np,scipy
from practical import *
from practical import _block_rms,_block_rms_scalar
from test_practical import tone,rmse

def db(a,b):return float(20*np.log10(max(a,1e-15)/max(b,1e-15)))
def run():
    e={k:[] for k in ('am','harmonics','onsets','tempo','duck','crossfeed','rider','wavelet','ring','median')};neg={};e['negative']=neg
    t=np.arange(96000)/SR
    for f,d in ((3,.2),(5,.3),(8,.5)):
        x=(tone()*(1+d*np.sin(2*np.pi*f*t))).astype(np.float32);r=amplitude_modulation_observe(x,f);assert r.status=='OBSERVED';e['am'].append(dict(rate=f,depth=d,estimated=r.detail['depth'],error=abs(d-r.detail['depth'])))
    neg['am_unmodulated']=amplitude_modulation_observe(tone()).status
    for g in (-3,-6,-12):
        h=tone();n=tone(712,a=.1);r=harmonic_residual_balance(h+n,residual_db=g);assert r.status=='RENDERED';e['harmonics'].append(dict(gain_db=g,rmse=rmse(r.audio,h+n*10**(g/20))))
    n=tone(713,a=.1);neg['harmonic_leakage_rmse']=rmse(harmonic_residual_balance(h+n).audio,h+n*10**(-6/20))
    for start in (12000,24000,36000):
        x=tone();x[:start]=0;x[start+12000:]=0;r=energy_onsets(x);e['onsets'].append(dict(start=start,frames=r.detail['frames']))
    x=tone();x[:24000]*=.05;neg['wanted_level_change_proposal']=energy_onsets(x).detail['frames']
    for period in (40,50,60):
        x=tone(n=480000);v=np.zeros(1000);v[::period]=1;r=tempo_periodicity(x,v);e['tempo'].append(dict(target=6000/period,estimate=r.detail.get('bpm'),status=r.status))
    neg['flat_novelty']=tempo_periodicity(x,np.zeros(1000)).status
    for cut in (3,6,9):
        x=tone();ref=tone(500,a=.4);ref[:24000]=0;ref[48000:]=0;r=external_sidechain_duck(x,ref,cut_db=cut);e['duck'].append(dict(request=cut,measured=db(np.std(x[25000:47000]),np.std(r.audio[25000:47000])),outside_equal=bool(np.array_equal(x[50000:],r.audio[50000:]))))
    neg['duck_wrong_reference_cut_db']=db(np.std(x),np.std(external_sidechain_duck(x,tone(500,a=.4)).audio))
    for mix in (.1,.25,.5):
        x=np.column_stack((tone(),np.zeros(96000,np.float32)));r=stereo_crossfeed(x,mix,12);e['crossfeed'].append(dict(mix=mix,direct_error=rmse(r.audio[:,0],(1-mix)*x[:,0]),opposite_delay_error=rmse(r.audio[12:,1],mix*x[:-12,0])))
    x=np.column_stack((tone(2000),tone(2000)));neg['mono_comb_notch_rms']=float(np.std(stereo_crossfeed(x,.5,12).audio[12:]))
    for a in (.04,.08,.16):
        x=tone(a=a);r=rms_gain_rider(x,-24,12);e['rider'].append(dict(input_dbfs=db(np.std(x),1),target=-24,output_dbfs=db(np.std(r.audio),1)))
    x=tone(a=.02);neg['wanted_quiet_gain_db']=db(np.std(rms_gain_rider(x,-24,12).audio),np.std(x))
    for seed in (28,29,30):
        rng=np.random.default_rng(seed);x=tone(100);n=rng.normal(0,.04,len(x)).astype(np.float32);r=cycle_spun_haar(x+n,n);single=cycle_spun_haar(x+n,n,shifts=1);e['wavelet'].append(dict(seed=seed,bypass=rmse(x+n,x),single=rmse(single.audio,x),cycle=rmse(r.audio,x),improvement_db=db(rmse(x+n,x),rmse(r.audio,x))))
    neg['wavelet_contaminated_ref_rmse']=rmse(cycle_spun_haar(tone(4000),tone(4000)).audio,tone(4000))
    for f in (500,1000,1500):
        x=tone();x[24000:28800]=0;v=x.copy();u=np.arange(4800)/SR;v[24000:28800]=.2*np.exp(-u/.03)*np.sin(2*np.pi*f*u);r=damped_ring_remove(v,24000,28800,f);e['ring'].append(dict(hz=f,bypass=rmse(v,x),after=rmse(r.audio,x),outside_equal=bool(np.array_equal(r.audio[:24000],v[:24000]) and np.array_equal(r.audio[28800:],v[28800:]))))
    neg['wanted_ring_loss_rmse']=rmse(r.audio,v)
    for f in (4000,6000,8000):
        x=tone();v=x.copy();v[24000:24240]+=tone(f,240,.4);r=temporal_median_spectral(v);e['median'].append(dict(hz=f,bypass=rmse(v,x),after=rmse(r.audio,x),improvement_db=db(rmse(v,x),rmse(r.audio,x))))
    neg['wanted_transient_rmse']=rmse(v,r.audio)
    x=tone();x[24000:28800]=0;v=x.copy();v[24000:28800]=.2*np.exp(-u/.03)*np.sin(2*np.pi*1000*u);ref=tone(600,a=.4);ref[:24000]=0;truth=external_sidechain_duck(x,ref);baseline=external_sidechain_duck(v,ref);r=damped_ring_remove(v,24000,28800);q=external_sidechain_duck(r.audio,ref);e['composition']=dict(before=rmse(baseline.audio,truth.audio),after=rmse(q.audio,truth.audio),frames=len(q.audio),duck_min_gain=q.detail['min_gain'])
    v=np.random.default_rng(28).normal(size=480013);a=[];b=[]
    for i in range(7):
        for fun,arr in ((_block_rms_scalar,a),(_block_rms,b)) if i%2==0 else ((_block_rms,b),(_block_rms_scalar,a)):
            start=time.perf_counter();out=fun(v,4800);arr.append(time.perf_counter()-start)
    e['optimization']=dict(frames=len(v),block=4800,scalar_s=a,vector_s=b,scalar_median=float(np.median(a)),vector_median=float(np.median(b)),max_delta=float(np.max(np.abs(_block_rms_scalar(v,4800)-_block_rms(v,4800)))))
    e['runtime']=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,scope='synthetic CPU only')
    return e
if __name__=='__main__':
    e=run();Path('evidence.json').write_text(json.dumps(e,indent=2)+'\n');print(json.dumps(e,indent=2))
